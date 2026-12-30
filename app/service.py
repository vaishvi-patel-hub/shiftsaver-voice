"""The brain: call-off logging, the outbound call loop, booking and escalation.

Everything Retell asks for during a live call (verify_caller, get_shift,
log_call_off, accept_shift, decline_shift) must answer in well under a second,
so these functions only read and write the local state file. Anything slow,
such as dialling the next person, runs after the response has been sent.
"""
import logging
from datetime import datetime, time, timedelta
from typing import Callable, Optional

from . import verification as vf
from .models import Shift
from .ranking import hard_constraint_failure, rank_candidates
from .security import new_code, suspicious_phrases
from .store import Store, new_id

log = logging.getLogger("shiftsaver.service")


def _spoken_code(calloff: dict) -> str:
    """The confirmation code as separate digits, so it is easy to hear. Empty for records made before codes existed."""
    code = calloff.get("confirmation_code")
    return f"Your confirmation code is {' '.join(code)}. " if code else ""


def _hours(n: float) -> timedelta:
    return timedelta(hours=n)

# Retell disconnection_reason -> our outcome label when nobody accepted or declined
NO_DECISION_OUTCOMES = {
    "voicemail_reached": "voicemail",
    "dial_no_answer": "no_answer",
    "dial_busy": "busy",
    "dial_failed": "dial_failed",
    "user_hangup": "hung_up",
    "inactivity": "no_answer",
}

Dialer = Callable[[str, str, dict, dict], str]  # (to_number, agent_id, variables, metadata) -> call_id


class ShiftService:
    def __init__(self, store: Store, ranking_cfg: dict, policy: dict, dialer: Dialer,
                 outbound_agent_id: str = "",
                 supervisor_phone: str = "", supervisor_name: str = "the supervisor",
                 clock: Optional[Callable[[], datetime]] = None,
                 sms: Optional[Callable[[str, str], str]] = None, callback_number: str = ""):
        self.store, self.cfg, self.policy, self.dial = store, ranking_cfg, policy, dialer
        self.outbound_agent_id = outbound_agent_id
        self.supervisor_phone, self.supervisor_name = supervisor_phone, supervisor_name
        self.clock = clock or (lambda: datetime.now(store.tz))
        self.sms = sms or (lambda to, body: "console")
        self.callback_number = callback_number or supervisor_phone

    # =================================================================== text messages
    def _text(self, to: str, body: str, kind: str) -> None:
        """Send a text and keep a copy in the outbox (the dashboard shows it in console mode)."""
        rec = {"at": self.clock().isoformat(), "to": to, "kind": kind, "body": body, "status": "sent"}
        try:
            rec["provider_id"] = self.sms(to, body)
        except Exception as exc:
            rec.update(status="failed", error=str(exc))
            log.error("SMS to %s failed: %s", to, exc)
        with self.store.transaction() as state:
            state.setdefault("sms_outbox", []).append(rec)
            state["sms_outbox"] = state["sms_outbox"][-200:]

    # =================================================================== inbound
    def _session(self, state: dict, call: dict) -> dict:
        cid = call.get("call_id", "unknown")
        if cid not in state["verifications"]:
            state["verifications"][cid] = vf.new_session(cid, call.get("from_number", ""))
        return state["verifications"][cid]

    def verify_caller(self, call: dict, employee_id: str, date_of_birth: str = "", pin: str = "") -> dict:
        now, outgoing = self.clock(), []
        with self.store.transaction() as state:
            s = self._session(state, call)
            outcome, info = vf.check_identity(s, state, self.store.staff, employee_id, date_of_birth, pin,
                                              self.policy, now, lambda to, code: outgoing.append((to, code)))
        for to, code in outgoing:  # texted after the state is saved; the code is never returned to the LLM
            self._text(to, f"Maple Grove staffing: your verification code is {code}. "
                           f"It expires in {self.policy['verification']['otp_ttl_minutes']} minutes. "
                           f"Never share it with anyone who calls you.", "verification_code")
        if outcome == "ok":
            return {"verified": True, "first_name": info,
                    "next_step": "Ask the caller to tell you the date and start time of the shift they cannot work. "
                                 "Do not suggest a shift yourself."}
        if outcome == "otp_sent":
            return {"verified": False, "code_sent": True, "first_name": info,
                    "say": "Thanks. For security, I've just texted a code to the phone number we have on file "
                           "for you. Please read me the code."}
        return self._verification_failure(call, outcome, info)

    def verify_code(self, call: dict, code: str) -> dict:
        with self.store.transaction() as state:
            s = self._session(state, call)
            outcome = vf.check_code(s, state, code, self.policy, self.clock())
        if outcome == "ok":
            return {"verified": True,
                    "next_step": "Ask the caller to tell you the date and start time of the shift they cannot work. "
                                 "Do not suggest a shift yourself."}
        if outcome == "expired":
            return {"verified": False, "say": "That code has expired. Please call back to try again."}
        return self._verification_failure(call, outcome, "")

    def _verification_failure(self, call: dict, outcome: str, info: str) -> dict:
        if outcome == "locked":
            self.escalate(f"Caller verification locked on call {call.get('call_id')} from "
                          f"{call.get('from_number')}" + (" (employee ID locked after repeated failures)"
                                                          if info == "employee" else ""),
                          call_id=call.get("call_id"))
            return {"verified": False, "locked": True,
                    "say": f"I'm sorry, I can't verify your identity on this call, so I can't record a call-off. "
                           f"I'm letting {self.supervisor_name} know right away and they will call you back "
                           f"on the number we have on file."}
        return {"verified": False, "locked": False,
                "say": "I couldn't verify those details. Please repeat your employee ID, date of birth and PIN."}

    def unlock_employee(self, employee_id: str) -> None:
        with self.store.transaction() as state:
            vf.unlock_employee(state, employee_id)

    def get_shift(self, call: dict, shift_date: str, start_time: str) -> dict:
        with self.store.transaction() as state:
            s = self._session(state, call)
            if s["status"] not in ("identity_ok", "verified"):
                return {"found": False, "say": "I need to verify your identity first."}
            ok, shift = vf.check_shift(s, self.store.shifts(state), shift_date, start_time, self.policy,
                                       state, self.clock())
            locked = s["status"] == "locked"
        if ok:
            return {"found": True, "shift_id": shift.id, "unit": shift.unit,
                    "date": f"{shift.start:%A, %B %d}", "start": f"{shift.start:%I:%M %p}",
                    "end": f"{shift.end:%I:%M %p}",
                    "next_step": "Read the shift back in one short sentence and ask them to confirm. "
                                 "If they confirm, ask briefly for a reason (optional) and call log_call_off."}
        if locked:
            self.escalate(f"Shift check failed twice on call {call.get('call_id')}", call_id=call.get("call_id"))
            return {"found": False, "locked": True,
                    "say": f"I can't match that to your schedule, so I'm passing this to {self.supervisor_name}, "
                           f"who will call you back shortly."}
        return {"found": False, "say": "I couldn't find that shift on your schedule. "
                                       "Could you tell me the date and start time again?"}

    def log_call_off(self, call: dict, reason: str) -> tuple[dict, Optional[str]]:
        """Returns (response for the agent, calloff_id to start dialling for)."""
        now = self.clock()
        with self.store.transaction() as state:
            s = self._session(state, call)
            if s["status"] != "verified":  # the LLM cannot talk its way past this line
                return {"logged": False, "say": "I can't log a call-off until your identity and shift are confirmed."}, None
            shift_id = s["shift_id"]
            existing = next((c for c in state["calloffs"].values() if c["shift_id"] == shift_id), None)
            if existing:  # idempotent: logging twice does nothing new
                return {"logged": True, "calloff_id": existing["id"],
                        "confirmation_code": existing.get("confirmation_code"),
                        "say": "That call-off is already recorded. " + _spoken_code(existing) +
                               "We are finding cover now."}, None
            shift = self.store.shift_by_id(shift_id, state)
            cid = self._new_calloff(state, shift, s["staff_id"], reason, call.get("call_id"), now)
            person = self.store.staff_by_id(s["staff_id"])
            co = state["calloffs"][cid]
        if self.policy["verification"].get("confirm_by_sms"):
            self._text(person.phone, f"Maple Grove staffing: your {shift.unit} shift on {shift.start:%a %b %d} at "
                                     f"{shift.start:%I:%M %p} has been called off. "
                                     f"Your confirmation code is {co['confirmation_code']}. If this wasn't you, call "
                                     f"{self.callback_number or 'the staffing office'} now.", "calloff_confirmation")
        return {"logged": True, "calloff_id": cid, "confirmation_code": co["confirmation_code"],
                "say": "Thank you. Your call-off is recorded. " + _spoken_code(co) +
                       "We're already finding cover. Feel better."}, cid

    def _new_calloff(self, state: dict, shift: Shift, staff_id: str, reason: str,
                     inbound_call_id: Optional[str], now: datetime) -> str:
        ranked, excluded = rank_candidates(shift, self.store.staff, now, schedule=self.store.shifts(state),
                                           cfg=self.cfg, pickups=self.store.pickup_times(state), anchor=self.store.anchor)
        cid = new_id("co")
        state["calloffs"][cid] = {
            "id": cid, "confirmation_code": new_code(4), "shift_id": shift.id, "called_off_by": staff_id, "reason": reason,
            "inbound_call_id": inbound_call_id, "logged_at": now.isoformat(), "status": "open",
            "ranked": [c.model_dump() for c in ranked], "excluded": [e.model_dump() for e in excluded],
            "next_index": 0, "offer_call_ids": [], "dialing": False,
            "filled_by": None, "filled_at": None,
        }
        state["shift_overrides"].setdefault(shift.id, {}).update(status="open")
        return cid

    # =================================================================== outbound
    def dispatch_next(self, calloff_id: str) -> Optional[str]:
        """Offer the shift to the next person on the list. One call at a time, never a blast."""
        now = self.clock()
        disp = self.policy["dispatch"]
        with self.store.transaction() as state:
            co = state["calloffs"].get(calloff_id)
            if not co or co["status"] != "open" or co["dialing"]:
                return None
            if any(state["offers"][c]["outcome"] == "pending" for c in co["offer_call_ids"]):
                return None  # someone is still on the phone with us
            shift = self.store.shift_by_id(co["shift_id"], state)
            minutes_left = (shift.start - now).total_seconds() / 60
            reason = None
            declines = self._daily_decline_counts(state, now)
            while True:
                if co["next_index"] >= len(co["ranked"]):
                    retry = []
                    if (disp.get("retry_no_answer", True) and not co.get("retry_done")
                            and minutes_left >= disp["escalate_minutes_before_shift"]):
                        retry = self._retry_candidates(state, co)
                    if not retry:
                        break
                    co["ranked"] += retry
                    co["retry_done"] = True
                cand = co["ranked"][co["next_index"]]
                person = self.store.staff_by_id(cand["staff_id"])
                eligibility = (hard_constraint_failure(shift, person, self.store.shifts(state),
                                                       self.cfg, self.store.anchor)
                               if person is not None else "No longer on the roster")
                if eligibility:
                    co.setdefault("suppressed_candidates", {})[cand["staff_id"]] = {
                        "reason": eligibility, "at": now.isoformat()}
                    log.info("Skipping ineligible %s for %s: %s", cand["staff_id"], calloff_id, eligibility)
                    co["next_index"] += 1
                    continue
                count = declines.get(cand["staff_id"], 0)
                if count < disp["max_declines_per_day"]:
                    break
                skip_reason = f"Declined {count} different call-offs today; daily decline limit reached"
                co.setdefault("suppressed_candidates", {})[cand["staff_id"]] = {
                    "reason": skip_reason, "at": now.isoformat()}
                log.info("Skipping %s for %s: %s", cand["staff_id"], calloff_id, skip_reason)
                co["next_index"] += 1
            if co["next_index"] >= len(co["ranked"]):
                reason = "No eligible candidates left on the list"
            elif len(co["offer_call_ids"]) >= disp["max_offers_per_calloff"]:
                reason = f"Reached the limit of {disp['max_offers_per_calloff']} offers"
            elif minutes_left < disp["escalate_minutes_before_shift"]:
                reason = f"Shift starts in {minutes_left:.0f} minutes and is still open"
            if reason:
                co["status"] = "escalated"
            else:
                cand = co["ranked"][co["next_index"]]
                co["next_index"] += 1
                co["dialing"] = True
        if reason:
            self.escalate(f"Shift {co['shift_id']} unfilled: {reason}", calloff_id=calloff_id)
            return None

        person = self.store.staff_by_id(cand["staff_id"])
        variables = {
            "first_name": person.first_name, "unit": shift.unit, "role": shift.role,
            "shift_day": f"{shift.start:%A, %B %d}", "start_time": f"{shift.start:%I:%M %p}".lstrip("0"),
            "end_time": f"{shift.end:%I:%M %p}".lstrip("0"), "community_name": "Maple Grove Senior Living",
            "alert_message": "",
        }
        try:
            call_id = self.dial(person.phone, self.outbound_agent_id, variables,
                                {"calloff_id": calloff_id, "staff_id": person.id})
            error = None
        except Exception as exc:  # blocked number, network error, bad config...
            call_id, error = new_id("failed"), str(exc)
            log.error("Dial failed for %s: %s", person.id, exc)
        with self.store.transaction() as state:
            co = state["calloffs"][calloff_id]
            co["dialing"] = False
            co["offer_call_ids"].append(call_id)
            state["offers"][call_id] = {
                "call_id": call_id, "calloff_id": calloff_id, "staff_id": person.id, "name": person.full_name,
                "rank": len(co["offer_call_ids"]), "placed_at": now.isoformat(),
                "outcome": "dial_failed" if error else "pending", "detail": error or "",
            }
            state["calls"].setdefault(call_id, {"call_id": call_id, "direction": "outbound",
                                                "staff_id": person.id, "calloff_id": calloff_id,
                                                "recorded_at": now.isoformat()})
        if error:
            return self.dispatch_next(calloff_id)  # move straight on to the next person
        return call_id

    def _daily_decline_counts(self, state: dict, now: datetime) -> dict[str, int]:
        today = now.astimezone(self.store.tz).date()
        declined: dict[str, set[str]] = {}
        for offer in state["offers"].values():
            if offer["outcome"] != "declined":
                continue
            timestamp = offer.get("declined_at")
            if timestamp is None:
                timestamp = offer["placed_at"]
                log.warning("Legacy decline %s has no declined_at; using placed_at", offer["call_id"])
            at = datetime.fromisoformat(timestamp)
            if at.tzinfo is None:
                raise ValueError(f"Decline timestamp for {offer['call_id']} must include a timezone")
            if at <= now and at.astimezone(self.store.tz).date() == today:
                declined.setdefault(offer["staff_id"], set()).add(offer["calloff_id"])
        return {staff_id: len(calloffs) for staff_id, calloffs in declined.items()}

    @staticmethod
    def _retry_candidates(state: dict, co: dict) -> list[dict]:
        """People whose every offer on this call-off ended in no answer or busy, best-ranked first."""
        outcomes: dict[str, set] = {}
        for cid in co["offer_call_ids"]:
            o = state["offers"][cid]
            outcomes.setdefault(o["staff_id"], set()).add(o["outcome"])
        return [dict(c, reason="Retry: did not answer earlier. " + c["reason"]) for c in co["ranked"]
                if outcomes.get(c["staff_id"]) and outcomes[c["staff_id"]] <= {"no_answer", "busy"}]

    def _book(self, state: dict, offer: dict, co: dict, now: datetime, detail: str = "") -> None:
        offer["outcome"] = "accepted"
        if detail:
            offer["detail"] = detail
        co.update(status="filled", filled_by=offer["staff_id"], filled_at=now.isoformat())
        state["shift_overrides"].setdefault(co["shift_id"], {}).update(
            assigned_staff_id=offer["staff_id"], status="filled")

    def accept_shift(self, call: dict) -> dict:
        now = self.clock()
        call_id = call.get("call_id")
        with self.store.transaction() as state:
            offer = state["offers"].get(call_id)
            if not offer:
                return {"booked": False, "say": "I'm sorry, I can't find the shift offer for this call."}
            co = state["calloffs"][offer["calloff_id"]]
            if co["filled_by"] == offer["staff_id"]:  # idempotent repeat (e.g. a retried request)
                return {"booked": True, "say": "You're confirmed for the shift. Thank you!"}
            if co["status"] != "open":
                offer["outcome"] = "too_late"
                return {"booked": False, "say": "Thank you so much, but that shift has just been covered. "
                                                "We'll keep you in mind next time."}
            self._book(state, offer, co, now)
        shift = self.store.shift_by_id(co["shift_id"])
        return {"booked": True, "say": f"You're booked for {shift.unit}, {shift.start:%A} "
                                       f"{shift.start:%I:%M %p} to {shift.end:%I:%M %p}. Thank you!"}

    def decline_shift(self, call: dict, reason: str, available_from: str = "") -> dict:
        if available_from.strip():
            partial = self._take_partial(call, available_from.strip())
            if partial:
                return partial
        with self.store.transaction() as state:
            offer = state["offers"].get(call.get("call_id"))
            if offer and offer["outcome"] == "pending":
                offer.update(outcome="declined",
                              declined_at=self.clock().isoformat(),
                             detail=reason + (f" (offered from {available_from}, could not be used)"
                                              if available_from.strip() else ""))
        # The next call is placed when Retell tells us this call has ended (see handle_webhook).
        return {"recorded": True, "say": "No problem at all, thanks for letting me know. Have a good day."}

    # =================================================================== webhooks
    def merge_call_history(self, calls: list[dict]) -> None:
        """Enrich display records only; never replay offers, bookings, or webhook events."""
        with self.store.transaction() as state:
            for call in calls:
                call_id = call["call_id"]
                rec = state["calls"].setdefault(call_id, {"call_id": call_id})
                rec.setdefault("recorded_at", self.clock().isoformat())
                rec.setdefault("direction", call.get("direction", "inbound"))
                session = state["verifications"].get(call_id, {})
                if session.get("staff_id"):
                    rec.setdefault("staff_id", session["staff_id"])
                for key in ("from_number", "to_number", "call_status", "start_timestamp",
                            "end_timestamp", "disconnection_reason", "transcript"):
                    if call.get(key) is not None and call[key] != "":
                        rec[key] = call[key]
                analysis = call.get("call_analysis") or {}
                if analysis.get("call_summary"):
                    rec["summary"] = analysis["call_summary"]
                if analysis.get("in_voicemail") is not None:
                    rec["in_voicemail"] = analysis["in_voicemail"]
                rec["history_synced_at"] = self.clock().isoformat()

    def handle_webhook(self, event: str, call: dict) -> Optional[str]:
        """Returns a calloff_id if the outbound loop should move on to the next person."""
        call_id = call.get("call_id", "")
        key = f"{event}:{call_id}"
        advance = None
        with self.store.transaction() as state:
            if key in state["seen_events"]:
                return None  # Retell retries webhooks; process each one once
            state["seen_events"] = (state["seen_events"] + [key])[-2000:]
            rec = state["calls"].setdefault(call_id, {"call_id": call_id})
            rec.setdefault("recorded_at", self.clock().isoformat())
            rec.setdefault("direction", call.get("direction", "inbound"))
            rec.update({k: call[k] for k in ("from_number", "to_number", "call_status", "start_timestamp",
                                             "end_timestamp", "disconnection_reason", "transcript") if k in call})
            if event == "call_ended" and rec.get("direction") == "inbound":
                hits = suspicious_phrases(call.get("transcript", ""), self.policy.get("security", {})
                                          .get("suspicious_phrases", []))
                if hits:
                    session = state["verifications"].get(call_id, {})
                    state.setdefault("security_alerts", []).append({
                        "at": self.clock().isoformat(), "call_id": call_id, "from_number": call.get("from_number"),
                        "phrases": hits, "verification": session.get("status", "none"),
                        "staff_id": session.get("staff_id")})
            self.store.append_event(
                "call_" + event.removeprefix("call_"), call_id=call_id, direction=rec.get("direction"),
                from_number=call.get("from_number"), to_number=call.get("to_number"),
                started=call.get("start_timestamp"), ended=call.get("end_timestamp"),
                outcome=self._call_outcome(state, call_id, call), transcript=call.get("transcript"),
                latency=call.get("latency"))
            if event == "call_analyzed":
                analysis = call.get("call_analysis") or {}
                rec["summary"] = analysis.get("call_summary", "")
                rec["in_voicemail"] = analysis.get("in_voicemail")
            if event == "call_ended":
                offer = state["offers"].get(call_id)
                if offer:
                    if offer["outcome"] == "pending":
                        reason = call.get("disconnection_reason", "")
                        offer["outcome"] = NO_DECISION_OUTCOMES.get(reason, "no_decision")
                        offer["detail"] = reason
                    co = state["calloffs"][offer["calloff_id"]]
                    if co["status"] == "open":
                        advance = co["id"]
        return advance

    @staticmethod
    def _call_outcome(state: dict, call_id: str, call: dict) -> str:
        offer = state["offers"].get(call_id)
        if offer:
            return offer["outcome"]
        session = state["verifications"].get(call_id)
        if session:
            return session.get("status", "")
        return call.get("disconnection_reason", "")

    def advance(self, calloff_id: str) -> Optional[str]:
        """Manual 'move on' (dashboard button) if a webhook never arrived."""
        with self.store.transaction() as state:
            co = state["calloffs"].get(calloff_id)
            if not co:
                return None
            for cid in co["offer_call_ids"]:
                if state["offers"][cid]["outcome"] == "pending":
                    state["offers"][cid].update(outcome="no_decision", detail="advanced manually")
            co["dialing"] = False
        return self.dispatch_next(calloff_id)

    # =================================================================== escalation
    def escalate(self, reason: str, calloff_id: Optional[str] = None, call_id: Optional[str] = None) -> None:
        """Escalation is a requirement, not a fallback: record it and phone the supervisor."""
        rec = {"id": new_id("esc"), "at": self.clock().isoformat(), "reason": reason,
               "calloff_id": calloff_id, "call_id": call_id, "supervisor_call_id": None}
        if self.outbound_agent_id and self.supervisor_phone:
            try:
                rec["supervisor_call_id"] = self.dial(self.supervisor_phone, self.outbound_agent_id,
                                                      {"alert_message": reason}, {"escalation": rec["id"]})
            except Exception as exc:
                rec["error"] = str(exc)
        with self.store.transaction() as state:
            state["escalations"].append(rec)
        log.warning("ESCALATION: %s", reason)

    # =================================================================== stretch: partial shift
    def _take_partial(self, call: dict, available_from: str) -> Optional[dict]:
        """"I can come at three": split the open shift, hold the second half for this person and
        rank only the uncovered first half. Returns None if the split is not possible (plain decline)."""
        now = self.clock()
        try:
            h, m = available_from.split(":")
            at = time(int(h), int(m))
        except ValueError:
            return None
        min_hours = self.policy["dispatch"].get("partial_min_hours", 2)
        with self.store.transaction() as state:
            offer = state["offers"].get(call.get("call_id"))
            if not offer or offer["outcome"] != "pending":
                return None
            co = state["calloffs"][offer["calloff_id"]]
            shift = self.store.shift_by_id(co["shift_id"], state)
            if co["status"] != "open" or not shift:
                return None
            split = next((dt for dt in (datetime.combine(d, at, shift.start.tzinfo)
                                        for d in sorted({shift.start.date(), shift.end.date()}))
                          if shift.start < dt < shift.end), None)
            if (not split or (split - shift.start).total_seconds() / 3600 < min_hours
                    or (shift.end - split).total_seconds() / 3600 < min_hours):
                return None
            person = self.store.staff_by_id(offer["staff_id"])
            n = sum(1 for e in state["extra_shifts"] if e.get("parent_id") == shift.id) + 1
            held = shift.model_copy(update={"id": f"{shift.id}-P{n}", "start": split, "status": "filled",
                                            "assigned_staff_id": None, "parent_id": shift.id})
            if hard_constraint_failure(held, person, self.store.shifts(state), self.cfg, self.store.anchor):
                return None
            held = held.model_copy(update={"assigned_staff_id": person.id})
            state["extra_shifts"].append(held.model_dump(mode="json"))
            state["shift_overrides"].setdefault(shift.id, {}).update(end=split.isoformat(), status="open")
            offer.update(outcome="partial", detail=f"takes {split:%H:%M}-{held.end:%H:%M}")
            open_part = self.store.shift_by_id(shift.id, state)
            ranked, excluded = rank_candidates(open_part, self.store.staff, now,
                                               schedule=self.store.shifts(state), cfg=self.cfg, pickups=self.store.pickup_times(state),
                                               anchor=self.store.anchor)
            asked = {state["offers"][c]["staff_id"] for c in co["offer_call_ids"]}
            co.update(ranked=[c.model_dump() for c in ranked if c.staff_id not in asked],
                      excluded=[e.model_dump() for e in excluded], next_index=0, retry_done=False)
        # the call ending triggers the next call, now for the uncovered first half only
        return {"recorded": True, "partial_booked": True,
                "say": f"Thank you! I've booked you from {split:%I:%M %p} to {held.end:%I:%M %p}. "
                       f"We'll find someone for the earlier hours."}

    # =================================================================== stretch: callback an hour later
    def _identified(self, state: dict, call: dict) -> Optional[dict]:
        s = self._session(state, call)
        return s if s["status"] in ("identity_ok", "verified") else None

    def _callback_offer(self, state: dict, staff_id: str) -> Optional[tuple[dict, dict]]:
        """The newest offer this person missed (voicemail or no answer) whose call-off is still open."""
        found = []
        for o in state["offers"].values():
            co = state["calloffs"].get(o["calloff_id"])
            if o["staff_id"] == staff_id and o["outcome"] in ("voicemail", "no_answer") and co \
                    and co["status"] == "open":
                found.append((o, co))
        return max(found, key=lambda t: t[0]["placed_at"]) if found else None

    def check_open_offer(self, call: dict) -> dict:
        now = self.clock()
        with self.store.transaction() as state:
            if not self._identified(state, call):
                return {"found": False, "say": "I need to verify your identity first."}
            hit = self._callback_offer(state, self._session(state, call)["staff_id"])
            shift = self.store.shift_by_id(hit[1]["shift_id"], state) if hit else None
        if not hit or shift.start <= now or shift.status != "open":
            return {"found": False, "say": "I don't see an open shift offer for you right now."}
        return {"found": True, "unit": shift.unit, "date": f"{shift.start:%A, %B %d}",
                "start": f"{shift.start:%I:%M %p}", "end": f"{shift.end:%I:%M %p}",
                "next_step": "Tell them in one sentence about this open shift and ask if they want it. "
                             "Only if they clearly say yes, call accept_callback_offer."}

    def accept_callback_offer(self, call: dict) -> dict:
        now = self.clock()
        with self.store.transaction() as state:
            s = self._identified(state, call)
            if not s:
                return {"booked": False, "say": "I need to verify your identity first."}
            hit = self._callback_offer(state, s["staff_id"])
            if not hit:
                return {"booked": False, "say": "I'm sorry, that shift has been covered or is no longer open."}
            offer, co = hit
            shift = self.store.shift_by_id(co["shift_id"], state)
            person = self.store.staff_by_id(s["staff_id"])
            if shift.start <= now or hard_constraint_failure(shift, person, self.store.shifts(state), self.cfg,
                                                             self.store.anchor):
                return {"booked": False, "say": "I'm sorry, I can't book that shift for you now."}
            self._book(state, offer, co, now, detail="callback")
        return {"booked": True, "say": f"You're booked for {shift.unit}, {shift.start:%A} "
                                       f"{shift.start:%I:%M %p} to {shift.end:%I:%M %p}. Thank you!"}

    # =================================================================== stretch: changes their mind
    def cancel_booking(self, call: dict, shift_date: str, start_time: str) -> tuple[dict, Optional[str]]:
        """Give back a shift they picked up. Re-opens it and carries the offer loop on from the next person.
        Returns (response, calloff_id to dial for)."""
        now = self.clock()
        cutoff = self.policy["dispatch"].get("cancel_cutoff_hours", 4)
        hhmm = start_time.strip().zfill(5)
        too_late = None
        with self.store.transaction() as state:
            s = self._identified(state, call)
            if not s:
                return {"cancelled": False, "say": "I need to verify your identity first."}, None
            mine = next((sh for sh in self.store.shifts(state)
                         if sh.assigned_staff_id == s["staff_id"] and sh.status == "filled"
                         and sh.start.date().isoformat() == shift_date.strip()
                         and sh.start.strftime("%H:%M") == hhmm), None)
            if not mine:
                return {"cancelled": False, "say": "I couldn't find a picked-up shift like that on your "
                                                   "schedule. Could you tell me the date and start time again?"}, None
            if (mine.start - now).total_seconds() / 3600 < cutoff:
                too_late = mine
            else:
                co = next((c for c in state["calloffs"].values()
                           if c["shift_id"] == mine.id and c["filled_by"] == s["staff_id"]), None)
                if co:  # an ordinary pickup: re-open the same call-off
                    for cid in co["offer_call_ids"]:
                        o = state["offers"][cid]
                        if o["staff_id"] == s["staff_id"] and o["outcome"] == "accepted":
                            o.update(outcome="withdrawn", detail="caller cancelled")
                    co.update(status="open", filled_by=None, filled_at=None, dialing=False)
                    ov = state["shift_overrides"].setdefault(mine.id, {})
                    ov.pop("assigned_staff_id", None)
                    ov["status"] = "open"
                    calloff_id = co["id"]
                else:  # the held half of a split shift becomes a call-off of its own
                    calloff_id = self._new_calloff(state, mine, s["staff_id"], "booking cancelled",
                                                   call.get("call_id"), now)
        if too_late:
            self.escalate(f"Caller asked to cancel {too_late.id} less than {cutoff}h before it starts "
                          f"(call {call.get('call_id')})", call_id=call.get("call_id"))
            return {"cancelled": False,
                    "say": f"I'm sorry, it's too close to the start to cancel here. I'm letting "
                           f"{self.supervisor_name} know, and they will call you."}, None
        return {"cancelled": True, "say": "No problem, I've taken you off that shift and we'll find "
                                          "someone else. Thanks for letting us know."}, calloff_id

    # =================================================================== stretch: shift swap
    def swap_shifts(self, call: dict, my_date: str, my_start: str, other_employee_id: str,
                    other_date: str, other_start: str) -> dict:
        """Two people trade shifts. Both must pass the same hard rules as any pickup."""
        now = self.clock()
        cutoff = self.policy["dispatch"].get("swap_cutoff_hours", 12)
        refusal = {"swapped": False, "say": f"I'm sorry, I can't arrange that swap. {self.supervisor_name} "
                                            f"can help with it during the day."}

        def find(shifts, staff_id, d, t):
            return next((sh for sh in shifts if sh.assigned_staff_id == staff_id and sh.status == "scheduled"
                         and sh.start.date().isoformat() == d.strip()
                         and sh.start.strftime("%H:%M") == t.strip().zfill(5)), None)

        with self.store.transaction() as state:
            s = self._identified(state, call)
            if not s:
                return {"swapped": False, "say": "I need to verify your identity first."}
            me = self.store.staff_by_id(s["staff_id"])
            other = next((p for p in self.store.staff if p.employee_id == other_employee_id.strip()), None)
            shifts = self.store.shifts(state)
            mine = find(shifts, me.id, my_date, my_start)
            theirs = find(shifts, other.id, other_date, other_start) if other and other.id != me.id else None
            if not (mine and theirs) or min(mine.start, theirs.start) < now + _hours(cutoff):
                return refusal
            for person, taking, leaving in ((me, theirs, mine), (other, mine, theirs)):
                rest = [sh for sh in shifts if sh.id != leaving.id]  # the shift they hand over no longer counts
                if hard_constraint_failure(taking, person, rest, self.cfg, self.store.anchor):
                    return refusal  # never say why: the other person's details stay private
            state["shift_overrides"].setdefault(mine.id, {}).update(assigned_staff_id=other.id, status="scheduled")
            state["shift_overrides"].setdefault(theirs.id, {}).update(assigned_staff_id=me.id, status="scheduled")
            state["swaps"].append({"at": now.isoformat(), "call_id": call.get("call_id"),
                                   "a": {"staff_id": me.id, "gave": mine.id, "got": theirs.id},
                                   "b": {"staff_id": other.id, "gave": theirs.id, "got": mine.id}})
        for person, got in ((me, theirs), (other, mine)):
            self._text(person.phone, f"Maple Grove staffing: your schedule changed by a shift swap. You now work "
                                     f"{got.unit} on {got.start:%a %b %d} {got.start:%I:%M %p}-{got.end:%I:%M %p}. "
                                     f"If this is wrong, call {self.callback_number or 'the staffing office'} now.",
                       "swap_confirmation")
        return {"swapped": True, "say": f"Done. You now have {theirs.unit} on {theirs.start:%A} at "
                                        f"{theirs.start:%I:%M %p}. We've texted you both."}
