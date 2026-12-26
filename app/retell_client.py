"""The only place that talks to Retell's API. Includes two safety nets:
  * DRY RUN: no real call is placed; a fake call_id is returned so you can drive the
    rest of the flow with scripts/simulate.py.
  * ALLOWLIST: a number that is not in ALLOWED_DIAL_NUMBERS is never dialled.
"""
import logging
import uuid
from typing import Optional

from .config import settings

log = logging.getLogger("shiftsaver.retell")


class DialBlocked(Exception):
    pass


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
