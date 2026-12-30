"""Test-session helper: the same commands on Windows, macOS and Linux.

Run from the project folder with the virtual environment active:

    python scripts/testkit.py preflight                 # is everything ready for a live test?
    python scripts/testkit.py reset                     # wipe call-offs, calls and bookings (API must be stopped)
    python scripts/testkit.py phones                    # list staff, phones, IDs and birth dates
    python scripts/testkit.py set-phone S001 +17325550101   # put a real test phone on a staff member
    python scripts/testkit.py env                       # show the test-relevant .env settings
    python scripts/testkit.py set-env RETELL_DRY_RUN false  # change one .env setting
    python scripts/testkit.py allow +17325550102        # add a number to ALLOWED_DIAL_NUMBERS
    python scripts/testkit.py disallow +17325550102     # remove a number from ALLOWED_DIAL_NUMBERS
    python scripts/testkit.py sessions                  # show why each caller did or did not verify
    python scripts/testkit.py set-pin S001 2357         # set a staff member's PIN (only its hash is stored)
    python scripts/testkit.py sms                       # show texts sent (codes, confirmations) - console mode
    python scripts/testkit.py alerts                    # show security alerts and locked employee IDs
    python scripts/testkit.py unlock 1001               # supervisor: unlock an employee ID (API must be running)

After set-phone, set-env, allow or disallow: restart the API (Ctrl+C, then the uvicorn command).
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAFF = ROOT / "data" / "staff.json"
ENV = ROOT / ".env"
STATE = ROOT / "data" / "state"
API = "http://127.0.0.1:8000"
E164 = re.compile(r"^\+1\d{10}$")
SHOWN_ENV = ["RETELL_DRY_RUN", "RETELL_VERIFY_SIGNATURE", "RETELL_FROM_NUMBER", "RETELL_OUTBOUND_AGENT_ID",
             "SUPERVISOR_PHONE", "ALLOWED_DIAL_NUMBERS", "DIAL_REDIRECT_TO", "TIMEZONE",
             "SMS_PROVIDER", "TWILIO_FROM_NUMBER", "SUPERVISOR_CALLBACK_NUMBER"]


def api_running() -> bool:
    try:
        import httpx
        return httpx.get(f"{API}/health", timeout=1).status_code == 200
    except Exception:
        return False


def read_env() -> dict:
    if not ENV.exists():
        sys.exit("No .env file. Create it first:  copy .env.example .env  (Windows)  or  cp .env.example .env")
    out = {}
    for line in ENV.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def write_env_value(key: str, value: str) -> None:
    lines = ENV.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.split("=", 1)[0].strip() == key and not line.lstrip().startswith("#"):
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    ENV.write_text("\n".join(lines) + "\n")


def allowed_list(env: dict) -> list[str]:
    return [x.strip() for x in env.get("ALLOWED_DIAL_NUMBERS", "").split(",") if x.strip()]


def restart_reminder():
    print("Now restart the API: press Ctrl+C in the API terminal, then run:  uvicorn app.main:app --reload --port 8000")


sys.path.insert(0, str(ROOT))


def read_state() -> dict:
    f = STATE / "state.json"
    if not f.exists():
        sys.exit("No state yet: no calls have reached the API since the last reset.")
    return json.loads(f.read_text())


# ----------------------------------------------------------------- commands
def cmd_set_pin(staff_id: str, pin: str):
    from app.security import hash_pin
    if not (pin.isdigit() and len(pin) == 4):
        sys.exit("PIN must be exactly 4 digits.")
    staff = json.loads(STAFF.read_text())
    person = next((s for s in staff if s["id"] == staff_id.upper()), None)
    if not person:
        sys.exit(f"No staff member {staff_id}.")
    person["pin_hash"] = hash_pin(person["id"], pin)
    STAFF.write_text(json.dumps(staff, indent=2))
    print(f"PIN set for {person['id']} {person['first_name']} {person['last_name']} (stored as a hash only).")
    restart_reminder()


def cmd_sms():
    st = read_state()
    if not st.get("sms_outbox"):
        print("No texts yet.")
    for m in st.get("sms_outbox", [])[-15:]:
        print(f"{m['at'][11:19]}  to {m['to']}  [{m['kind']}, {m['status']}]\n    {m['body']}")


def cmd_alerts():
    st = read_state()
    for a in st.get("security_alerts", []):
        print(f"ALERT {a['at'][11:19]} call {a['call_id']} from {a['from_number']}: {', '.join(a['phrases'])} "
              f"(verification: {a['verification']})")
    for emp, lock in st.get("employee_locks", {}).items():
        print(f"LOCKED employee ID {emp} since {lock['at'][11:19]}: {lock['reason']}. "
              f"Unlock:  python scripts/testkit.py unlock {emp}")
    if not st.get("security_alerts") and not st.get("employee_locks"):
        print("No security alerts and no locked employee IDs.")


def cmd_unlock(employee_id: str):
    import httpx
    if not api_running():
        sys.exit("Start the API first; unlocking goes through it.")
    httpx.post(f"{API}/api/employees/{employee_id}/unlock", timeout=5)
    print(f"Employee ID {employee_id} unlocked.")


def cmd_reset():
    if api_running():
        sys.exit("The API is still running. Press Ctrl+C in the API terminal first, then run reset again.")
    if STATE.exists():
        shutil.rmtree(STATE)
        print("Deleted data/state: no call-offs, calls, bookings or escalations remain.")
    else:
        print("Already clean: data/state does not exist.")
    print("Start the API again:  uvicorn app.main:app --reload --port 8000")


def cmd_phones():
    staff = json.loads(STAFF.read_text())
    print(f"{'ID':<5} {'Name':<16} {'Phone':<13} {'Emp ID':<7} {'Born':<11} Status")
    for s in staff:
        name = f"{s['first_name']} {s['last_name']}"
        print(f"{s['id']:<5} {name:<16} {s['phone']:<13} {s['employee_id']:<7} {s['date_of_birth']:<11} {s['status']}")
    print("\nPhones starting +1555 are fictional and can never ring.")


def cmd_set_phone(staff_id: str, phone: str):
    if not E164.match(phone):
        sys.exit("Phone must be E.164: +1 then 10 digits, no spaces, e.g. +17325550101")
    staff = json.loads(STAFF.read_text())
    person = next((s for s in staff if s["id"] == staff_id.upper()), None)
    if not person:
        sys.exit(f"No staff member {staff_id}. Run:  python scripts/testkit.py phones")
    old = person["phone"]
    person["phone"] = phone
    STAFF.write_text(json.dumps(staff, indent=2))
    print(f"{person['id']} {person['first_name']} {person['last_name']}: {old} -> {phone}")
    if phone not in allowed_list(read_env()):
        print(f"Note: {phone} is not in ALLOWED_DIAL_NUMBERS, so it will not be dialled. "
              f"To allow it:  python scripts/testkit.py allow {phone}")
    restart_reminder()


def cmd_env():
    env = read_env()
    for k in SHOWN_ENV:
        v = env.get(k, "")
        if k.endswith("AGENT_ID") and len(v) > 12:
            v = v[:10] + "..."
        print(f"{k:<28} {v or '(empty)'}")
    key = env.get("RETELL_API_KEY", "")
    print(f"{'RETELL_API_KEY':<28} {'set' if key and not key.startswith('key_xxxx') else '(not set)'}")


def cmd_set_env(key: str, value: str):
    read_env()
    write_env_value(key, value)
    print(f"{key}={value}")
    restart_reminder()


def cmd_allow(phone: str, add: bool):
    if not E164.match(phone):
        sys.exit("Phone must be E.164: +1 then 10 digits, e.g. +17325550101")
    nums = allowed_list(read_env())
    if add and phone not in nums:
        nums.append(phone)
    if not add:
        nums = [n for n in nums if n != phone]
    write_env_value("ALLOWED_DIAL_NUMBERS", ",".join(nums))
    print("ALLOWED_DIAL_NUMBERS=" + ",".join(nums))
    restart_reminder()


def cmd_sessions():
    st = read_state()
    if not st["verifications"]:
        print("No verification attempts yet.")
    for cid, s in st["verifications"].items():
        print(f"\nCall {cid} from {s['from_number']}: {s['status'].upper()} "
              f"(staff {s['staff_id'] or '-'}, shift {s['shift_id'] or '-'}, failures {s['failed_attempts']})")
        for line in s["log"]:
            print(f"   - {line}")


def cmd_preflight():
    env = read_env()
    staff = json.loads(STAFF.read_text())
    ok = True

    def check(cond, good, bad):
        nonlocal ok
        print(("  OK    " if cond else "  FIX   ") + (good if cond else bad))
        ok &= bool(cond)

    dry = env.get("RETELL_DRY_RUN", "true").lower() == "true"
    print(f"Mode: {'DRY RUN (no real outbound calls; use this for the simulator)' if dry else 'LIVE (real outbound calls; do not use the simulator)'}\n")
    check(api_running(), "API is running on port 8000",
          "API not running. Start it:  uvicorn app.main:app --reload --port 8000")
    key = env.get("RETELL_API_KEY", "")
    check(key and not key.startswith("key_xxxx"), "RETELL_API_KEY is set",
          "Set your key:  python scripts/testkit.py set-env RETELL_API_KEY key_...")
    maria = next(s for s in staff if s["id"] == "S001")
    check(not maria["phone"].startswith("+1555"), f"Maria Lopez (S001) phone is {maria['phone']}",
          "Maria Lopez still has a fictional phone. Run:  python scripts/testkit.py set-phone S001 +1YOURNUMBER")
    if not dry:
        aid = env.get("RETELL_OUTBOUND_AGENT_ID", "")
        check(aid.startswith("agent_") and "xxxx" not in aid, "Outbound agent ID is set",
              "Set it:  python scripts/testkit.py set-env RETELL_OUTBOUND_AGENT_ID agent_...")
        check(E164.match(env.get("RETELL_FROM_NUMBER", "")) and not env["RETELL_FROM_NUMBER"].startswith("+1000"),
              "RETELL_FROM_NUMBER is set", "Set it:  python scripts/testkit.py set-env RETELL_FROM_NUMBER +1...")
        allowed, redirect = allowed_list(env), env.get("DIAL_REDIRECT_TO", "")
        if redirect:
            check(redirect in allowed, f"All outbound calls redirect to {redirect}, which is allowed",
                  f"Allow the redirect number:  python scripts/testkit.py allow {redirect}")
        else:
            for sid in ("S013", "S014", "S009"):
                p = next(s for s in staff if s["id"] == sid)
                check(p["phone"] in allowed, f"{sid} {p['first_name']} {p['last_name']} {p['phone']} is allowed",
                      f"{sid} {p['first_name']} {p['last_name']} ({p['phone']}) will be skipped. Set a real phone "
                      f"with set-phone, then allow it.")
    check(not (STATE / "state.json").exists() or not json.loads((STATE / "state.json").read_text())["calloffs"],
          "No old call-offs (clean start)", "Old call-offs present. Stop the API, then:  python scripts/testkit.py reset")
    print("\nReady." if ok else "\nFix the items marked FIX, then run preflight again.")


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        cmd = a[0] if a else "help"
        if cmd == "reset": cmd_reset()
        elif cmd == "phones": cmd_phones()
        elif cmd == "set-phone": cmd_set_phone(a[1], a[2])
        elif cmd == "env": cmd_env()
        elif cmd == "set-env": cmd_set_env(a[1], a[2])
        elif cmd == "allow": cmd_allow(a[1], True)
        elif cmd == "disallow": cmd_allow(a[1], False)
        elif cmd == "sessions": cmd_sessions()
        elif cmd == "preflight": cmd_preflight()
        elif cmd == "set-pin": cmd_set_pin(a[1], a[2])
        elif cmd == "sms": cmd_sms()
        elif cmd == "alerts": cmd_alerts()
        elif cmd == "unlock": cmd_unlock(a[1])
        else: print(__doc__)
    except IndexError:
        print(__doc__)
