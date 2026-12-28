import os
from collections.abc import Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from shiftsaver_voice_api.dashboard.api_client import DashboardConfigurationError


def carecenter_timezone_from_env(
    environ: Mapping[str, str] | None = None,
) -> str:
    values = os.environ if environ is None else environ
    timezone_name = values.get("CARETAKER_CARECENTER_TIMEZONE", "").strip()
    if not timezone_name:
        raise DashboardConfigurationError(
            "CARETAKER_CARECENTER_TIMEZONE is required."
        )
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise DashboardConfigurationError(
            "CARETAKER_CARECENTER_TIMEZONE must be a valid IANA timezone."
        ) from error
    return timezone_name
