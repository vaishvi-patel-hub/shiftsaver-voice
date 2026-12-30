"""The only place that talks to Retell's API. Includes two safety nets:
  * DRY RUN: no real call is placed; a fake call_id is returned so you can drive the
    rest of the flow with scripts/simulate.py.
  * ALLOWLIST: a number that is not in ALLOWED_DIAL_NUMBERS is never dialled.
"""
import logging
import uuid
from urllib.parse import quote
from typing import Optional

import httpx

from .config import settings

log = logging.getLogger("shiftsaver.retell")


class DialBlocked(Exception):
    pass


class HistoryError(Exception):
    pass


def history_client() -> httpx.Client:
    return httpx.Client(base_url="https://api.retellai.com",
                        headers={"Authorization": f"Bearer {settings.retell_api_key}"},
                        timeout=10)


def fetch_call_history(call_ids: list[str]) -> tuple[list[dict], bool]:
    """List only this application's calls, then retrieve full transcripts (v3 omits them)."""
    if not call_ids:
        return [], False
    operation = "list"
    try:
        with history_client() as client:
            response = client.post("/v3/list-calls", json={
                "filter_criteria": {"call_id": {"type": "enum", "op": "in", "value": call_ids}},
                "sort_order": "descending", "limit": len(call_ids)})
            response.raise_for_status()
            page = response.json()
            if not isinstance(page, dict) or not isinstance(page.get("items"), list) \
                    or not isinstance(page.get("has_more"), bool):
                raise HistoryError("Retell returned an invalid call-list response")
            records, seen = [], set()
            for item in page["items"]:
                call_id = item.get("call_id") if isinstance(item, dict) else None
                if call_id not in call_ids or call_id in seen:
                    raise HistoryError("Retell returned an unexpected or duplicate call ID")
                seen.add(call_id)
                operation = "retrieve"
                response = client.get(f"/v2/get-call/{quote(call_id, safe='')}")
                response.raise_for_status()
                record = response.json()
                if not isinstance(record, dict) or record.get("call_id") != call_id:
                    raise HistoryError("Retell returned a mismatched call record")
                analysis = record.get("call_analysis")
                if analysis is not None and not isinstance(analysis, dict):
                    raise HistoryError("Retell returned invalid call analysis")
                for field in ("transcript", "direction", "call_status", "from_number", "to_number"):
                    if record.get(field) is not None and not isinstance(record[field], str):
                        raise HistoryError(f"Retell returned an invalid {field} field")
                records.append(record)
            return records, page["has_more"]
    except httpx.HTTPStatusError as exc:
        raise HistoryError(f"Retell history {operation} request failed (HTTP {exc.response.status_code})") from exc
    except httpx.RequestError as exc:
        raise HistoryError("Retell history request could not reach the provider") from exc
    except ValueError as exc:
        raise HistoryError("Retell history response was not valid JSON") from exc


def resolve_destination(to_number: str) -> str:
    dest = settings.dial_redirect_to or to_number
    if dest not in settings.allowed_dial_numbers:
        raise DialBlocked(f"{dest} is not in ALLOWED_DIAL_NUMBERS")
    return dest


def place_call(to_number: str, agent_id: str, variables: dict[str, str], metadata: dict) -> str:
    """Start an outbound call and return Retell's call_id."""
    if settings.dry_run:
        call_id = f"dry_{uuid.uuid4().hex[:10]}"
        log.warning("DRY RUN: would call %s with agent %s vars=%s", to_number, agent_id, variables)
        return call_id
    dest = resolve_destination(to_number)
    from retell import Retell  # imported here so tests do not need network access
    client = Retell(api_key=settings.retell_api_key)
    resp = client.call.create_phone_call(
        from_number=settings.from_number,
        to_number=dest,
        override_agent_id=agent_id,
        retell_llm_dynamic_variables={k: str(v) for k, v in variables.items()},  # strings only
        metadata=metadata,
    )
    log.info("Placed call %s to %s", resp.call_id, dest)
    return resp.call_id


def verify_signature(raw_body: str, signature: Optional[str]) -> bool:
    """True if the request really came from Retell (or if checking is switched off)."""
    if not settings.verify_signature:
        return True
    if not signature:
        return False
    from retell import Retell
    return Retell(api_key=settings.retell_api_key).verify(raw_body, api_key=settings.retell_api_key,
                                                          signature=signature)
