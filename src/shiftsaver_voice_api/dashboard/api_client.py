import os
from collections.abc import Mapping
from datetime import datetime
from typing import TypeVar
from urllib.parse import quote, urlparse

import httpx
from pydantic import BaseModel, ValidationError

from shiftsaver_voice_api.schemas.coverage import (
    CallOffListResponse,
    CoverageCaseDetail,
    CoverageCaseListResponse,
)

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class DashboardConfigurationError(ValueError):
    """Raised when the dashboard cannot be configured safely."""


class DashboardAPIError(RuntimeError):
    """Raised when the dashboard API cannot provide a valid response."""


class DashboardAPIClient:
    def __init__(
        self,
        base_url: str,
        service_api_key: str,
        *,
        timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        parsed_url = urlparse(base_url)
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.hostname
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise DashboardConfigurationError(
                "CARETAKER_API_BASE_URL must be a valid HTTP(S) URL."
            )
        if not service_api_key.strip():
            raise DashboardConfigurationError(
                "CARETAKER_SERVICE_API_KEY is required."
            )
        if parsed_url.scheme == "http" and parsed_url.hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise DashboardConfigurationError(
                "HTTPS is required for non-loopback dashboard API connections."
            )

        self._client = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            headers={"X-API-Key": service_api_key},
            timeout=timeout,
            transport=transport,
        )

    @classmethod
    def from_env(
        cls, environ: Mapping[str, str] | None = None
    ) -> "DashboardAPIClient":
        values = os.environ if environ is None else environ
        base_url = values.get("CARETAKER_API_BASE_URL", "").strip()
        service_api_key = values.get("CARETAKER_SERVICE_API_KEY", "").strip()
        if not base_url or not service_api_key:
            raise DashboardConfigurationError(
                "CARETAKER_API_BASE_URL and CARETAKER_SERVICE_API_KEY are required."
            )
        return cls(base_url, service_api_key)

    def list_coverage_cases(
        self,
        *,
        states: list[str] | None = None,
        opened_from: datetime | None = None,
        opened_to: datetime | None = None,
    ) -> CoverageCaseListResponse:
        params: list[tuple[str, str]] = []
        if states:
            params.extend(("state", state) for state in states)
        if opened_from is not None:
            params.append(("opened_from", opened_from.isoformat()))
        if opened_to is not None:
            params.append(("opened_to", opened_to.isoformat()))
        return self._get(
            "coverage-cases",
            CoverageCaseListResponse,
            params=params,
        )

    def list_call_offs(
        self,
        *,
        confirmed_from: datetime | None = None,
        confirmed_to: datetime | None = None,
    ) -> CallOffListResponse:
        params: dict[str, str] = {}
        if confirmed_from is not None:
            params["confirmed_from"] = confirmed_from.isoformat()
        if confirmed_to is not None:
            params["confirmed_to"] = confirmed_to.isoformat()
        return self._get("call-offs", CallOffListResponse, params=params)

    def get_coverage_case(self, case_id: str) -> CoverageCaseDetail:
        return self._get(
            f"coverage-cases/{quote(case_id, safe='')}",
            CoverageCaseDetail,
        )

    def close(self) -> None:
        self._client.close()

    def _get(
        self,
        path: str,
        response_model: type[ResponseModel],
        *,
        params: dict[str, str] | list[tuple[str, str]] | None = None,
    ) -> ResponseModel:
        try:
            response = self._client.get(path, params=params)
            response.raise_for_status()
            payload = response.json()
            return response_model.model_validate(payload)
        except httpx.TimeoutException as error:
            raise DashboardAPIError(
                "The dashboard API request timed out."
            ) from error
        except httpx.HTTPStatusError as error:
            if error.response.status_code in {401, 403}:
                message = "Dashboard API authorization failed."
            elif error.response.status_code == 404:
                message = "The requested coverage record was not found."
            else:
                message = "Dashboard data is currently unavailable."
            raise DashboardAPIError(message) from error
        except httpx.HTTPError as error:
            raise DashboardAPIError(
                "Dashboard data is currently unavailable."
            ) from error
        except (ValueError, ValidationError) as error:
            raise DashboardAPIError(
                "The dashboard API returned invalid data."
            ) from error
