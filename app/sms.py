"""Text messages: one-time codes and call-off confirmations.

SMS_PROVIDER=console (default): nothing is sent. The service records every message in
state["sms_outbox"], so you can read the code on the dashboard or with
`python scripts/testkit.py sms`. SMS_PROVIDER=twilio sends real texts through Twilio's REST API.
Real texts obey the same ALLOWED_DIAL_NUMBERS list as calls.
"""
import logging

import httpx

from .config import settings
from .retell_client import DialBlocked

log = logging.getLogger("shiftsaver.sms")


def send_sms(to: str, body: str) -> str:
    """Send a text and return a provider message ID (or 'console')."""
    if settings.sms_provider != "twilio":
        log.warning("CONSOLE SMS to %s: %s", to, body)
        return "console"
    if to not in settings.allowed_dial_numbers:
        raise DialBlocked(f"{to} is not in ALLOWED_DIAL_NUMBERS")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_sid}/Messages.json"
    r = httpx.post(url, data={"From": settings.twilio_from, "To": to, "Body": body},
                   auth=(settings.twilio_sid, settings.twilio_token), timeout=5)
    r.raise_for_status()
    return r.json().get("sid", "")
