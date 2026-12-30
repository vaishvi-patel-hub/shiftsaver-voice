"""FastAPI app: the endpoints Retell calls, plus a small read API for the dashboard.

Run locally:   uvicorn app.main:app --reload --port 8000
Docs:          http://127.0.0.1:8000/docs
"""
import json
import logging
import time
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import ValidationError

from . import retell_client
from .config import settings
from .models import (CancelBookingArgs, DeclineArgs, SwapShiftsArgs, GetShiftArgs, LogCallOffArgs, RetellFunctionRequest, RetellWebhook,
                     VerifyCallerArgs, VerifyCodeArgs)
from .sms import send_sms
from .ranking import rank_candidates
from .service import ShiftService
from .store import Store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="ShiftSaver Voice", version="0.1.0")

_service: Optional[ShiftService] = None


def get_service() -> ShiftService:
    """One service per process. Tests replace this with their own (see tests/conftest.py)."""
    global _service
    if _service is None:
        store = Store(settings.data_dir, settings.state_dir, settings.timezone)
        _service = ShiftService(store, settings.ranking, settings.policy, retell_client.place_call,
                                outbound_agent_id=settings.outbound_agent_id,
                                supervisor_phone=settings.supervisor_phone,
                                supervisor_name=settings.supervisor_name,
                                sms=send_sms, callback_number=settings.supervisor_callback_number)
    return _service


async def retell_body(request: Request) -> dict:
    """Read the raw body, check the Retell signature, then parse JSON."""
    raw = (await request.body()).decode("utf-8")
    if not retell_client.verify_signature(raw, request.headers.get("x-retell-signature")):
        raise HTTPException(status_code=401, detail="Invalid Retell signature")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Body is not valid JSON")


def _parse(model, data):
    try:
        return model(**data)
    except ValidationError as exc:
        # 422 with a readable message. Retell passes the error text to the LLM.
        raise HTTPException(status_code=422, detail=exc.errors(include_url=False))


# ------------------------------------------------------------------ health
@app.get("/")
def root():
    return {"service": "ShiftSaver Voice", "status": "ok", "dry_run": settings.dry_run}


@app.get("/health")
def health():
    return {"status": "ok"}


# ------------------------------------------------------------------ Retell custom functions
@app.post("/functions/{name}")
async def retell_function(name: str, background: BackgroundTasks, body: dict = Depends(retell_body),
                          svc: ShiftService = Depends(get_service)):
    started = time.perf_counter()
    try:
        return _run_function(name, background, body, svc)
    finally:
        svc.store.append_event("function", function=name, call_id=(body.get("call") or {}).get("call_id"),
                               duration_ms=round((time.perf_counter() - started) * 1000, 2))


def _run_function(name: str, background: BackgroundTasks, body: dict, svc: ShiftService):
    req = _parse(RetellFunctionRequest, body)
    call = req.call
    if name == "verify_caller":
        a = _parse(VerifyCallerArgs, req.args)
        return svc.verify_caller(call, a.employee_id, a.date_of_birth, a.pin)
    if name == "verify_code":
        a = _parse(VerifyCodeArgs, req.args)
        return svc.verify_code(call, a.code)
    if name == "get_shift":
        a = _parse(GetShiftArgs, req.args)
        return svc.get_shift(call, a.shift_date, a.start_time)
    if name == "log_call_off":
        a = _parse(LogCallOffArgs, req.args)
        result, calloff_id = svc.log_call_off(call, a.reason)
        if calloff_id:
            background.add_task(svc.dispatch_next, calloff_id)  # dial AFTER we have answered Retell
        return result
    if name == "accept_shift":
        return svc.accept_shift(call)
    if name == "decline_shift":
        a = _parse(DeclineArgs, req.args)
        return svc.decline_shift(call, a.reason, a.available_from)
    if name == "check_open_offer":
        return svc.check_open_offer(call)
    if name == "accept_callback_offer":
        return svc.accept_callback_offer(call)
    if name == "cancel_booking":
        a = _parse(CancelBookingArgs, req.args)
        result, calloff_id = svc.cancel_booking(call, a.shift_date, a.start_time)
        if calloff_id:
            background.add_task(svc.dispatch_next, calloff_id)
        return result
    if name == "swap_shifts":
        a = _parse(SwapShiftsArgs, req.args)
        return svc.swap_shifts(call, a.my_shift_date, a.my_start_time, a.other_employee_id,
                               a.other_shift_date, a.other_start_time)
    raise HTTPException(status_code=404, detail=f"Unknown function {name}")


# ------------------------------------------------------------------ Retell webhooks
@app.post("/webhooks/retell")
async def retell_webhook(background: BackgroundTasks, body: dict = Depends(retell_body),
                         svc: ShiftService = Depends(get_service)):
    wh = _parse(RetellWebhook, body)
    advance = svc.handle_webhook(wh.event, wh.call)
    if advance:
        background.add_task(svc.dispatch_next, advance)
    return Response(status_code=204)  # acknowledge fast; Retell waits only 10 s


# ------------------------------------------------------------------ read API for the dashboard
@app.get("/api/staff")
def api_staff(svc: ShiftService = Depends(get_service)):
    state, now = svc.store.snapshot(), svc.clock()
    return [{**s.model_dump(), **svc.store.work_summary(s.id, now, state),
             "declined_offers": [o for o in state["offers"].values()
                                 if o["staff_id"] == s.id and o["outcome"] == "declined"]}
            for s in svc.store.staff]


@app.get("/api/shifts")
def api_shifts(svc: ShiftService = Depends(get_service)):
    return [s.model_dump(mode="json") for s in svc.store.shifts()]


@app.get("/api/state")
def api_state(svc: ShiftService = Depends(get_service)):
    st = svc.store.snapshot()
    return {k: st[k] for k in ("calloffs", "offers", "calls", "escalations", "sms_outbox", "security_alerts",
                               "employee_locks", "swaps")}


@app.get("/api/latency")
def api_latency(svc: ShiftService = Depends(get_service)):
    """Per-function timings and Retell's own per-call latency, from the call-event log."""
    ev = svc.store.read_events()
    return {"functions": [e for e in ev if e.get("kind") == "function"],
            "calls": [e for e in ev if e.get("kind") == "call_ended"]}


@app.post("/api/calls/sync")
def api_sync_calls(request: Request, limit: int = Query(default=20, ge=1, le=50),
                   svc: ShiftService = Depends(get_service)):
    """Explicit supervisor action; provider I/O stays out of mid-call functions and refreshes."""
    if request.client is None or request.client.host not in {"127.0.0.1", "::1"} \
            or request.headers.get("x-forwarded-for") or request.headers.get("forwarded"):
        raise HTTPException(status_code=403, detail="Transcript sync is a local supervisor action")
    if not settings.retell_api_key:
        raise HTTPException(status_code=503, detail="RETELL_API_KEY is required for transcript sync")
    state = svc.store.snapshot()
    known = list(dict.fromkeys([*state["verifications"], *state["offers"], *state["calls"]]))
    selected = list(reversed(known))[:limit]
    try:
        calls, has_more = retell_client.fetch_call_history(selected)
    except retell_client.HistoryError as exc:
        logging.getLogger("shiftsaver.history").error("%s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    svc.merge_call_history(calls)
    return {"synced": len(calls), "transcripts": sum(bool(c.get("transcript")) for c in calls),
            "not_returned": len(selected) - len(calls), "has_more": has_more,
            "remaining_local": max(0, len(known) - limit)}


@app.post("/api/employees/{employee_id}/unlock")
def api_unlock(employee_id: str, svc: ShiftService = Depends(get_service)):
    """Supervisor action: clear an employee ID that was locked after repeated failures."""
    svc.unlock_employee(employee_id)
    return {"unlocked": employee_id}


@app.get("/api/shifts/{shift_id}/candidates")
def api_candidates(shift_id: str, svc: ShiftService = Depends(get_service)):
    """get_candidates: the ranked list for any shift, for checking the ranker by hand."""
    shift = svc.store.shift_by_id(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="No such shift")
    ranked, excluded = rank_candidates(shift, svc.store.staff, svc.clock(), schedule=svc.store.shifts(),
                                       cfg=svc.cfg, pickups=svc.store.pickup_times(), anchor=svc.store.anchor)
    return {"shift": shift.model_dump(mode="json"), "ranked": [c.model_dump() for c in ranked],
            "excluded": [e.model_dump() for e in excluded]}


@app.post("/api/calloffs/{calloff_id}/advance")
def api_advance(calloff_id: str, svc: ShiftService = Depends(get_service)):
    return {"call_id": svc.advance(calloff_id)}
