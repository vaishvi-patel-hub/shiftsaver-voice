"""Write the synthetic roster (data/staff.json) and schedule (data/shifts.json).

Everything here is invented. Shift days are stored as offsets from "today"
(day 0 = today, day 1 = tomorrow, day -1 = yesterday) so the demo data always
looks current, whatever date you run it on.

Run:  python scripts/make_sample_data.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.security import hash_pin  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"

DAY = ("07:00", "15:00")
EVE = ("15:00", "23:00")
NIGHT = ("23:00", "07:00")  # ends the next morning

MC, AL, SN = "Memory Care", "Assisted Living", "Skilled Nursing"

staff = [
    # id, first, last, role, certs, units, acuity, desired, max, rate, status, unavailable, pickups
    dict(id="S001", first_name="Maria", last_name="Lopez", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=21.0,
         notes="The caregiver who calls off in the demo."),
    dict(id="S002", first_name="James", last_name="Carter", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.5,
         notes="HARD CASE: worked until 23:00 last night. Excluded at 07:00: 8h rest is below the 10h minimum."),
    dict(id="S003", first_name="Aisha", last_name="Khan", role="CNA", certifications=["Dementia Care"],
         units=[MC, AL], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=56, hourly_rate=22.0,
         notes="HARD CASE: already at 40h this week, so this shift would be overtime."),
    dict(id="S004", first_name="Robert", last_name="Chen", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=2, desired_weekly_hours=40, max_weekly_hours=60, hourly_rate=20.0,
         notes="HARD CASE: 56h this week; one more shift breaks the 60h hard cap."),
    dict(id="S005", first_name="Priya", last_name="Patel", role="LPN", certifications=["Dementia Care", "Medication Administration"],
         units=[MC, SN], max_acuity=3, desired_weekly_hours=36, max_weekly_hours=48, hourly_rate=31.0,
         notes="HARD CASE: wrong role for a CNA shift (we do not up-skill-substitute automatically)."),
    dict(id="S006", first_name="Daniel", last_name="Okafor", role="CNA", certifications=[],
         units=[AL], max_acuity=1, desired_weekly_hours=32, max_weekly_hours=40, hourly_rate=19.0,
         notes="HARD CASE: no Dementia Care certification, so cannot work Memory Care."),
    dict(id="S007", first_name="Grace", last_name="Kim", role="CNA", certifications=["Dementia Care"],
         units=[MC, AL], max_acuity=2, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.0,
         notes="HARD CASE: already working Assisted Living at the same time tomorrow."),
    dict(id="S008", first_name="Luis", last_name="Rivera", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=21.5,
         unavailable_days=[1], notes="HARD CASE: approved time off tomorrow."),
    dict(id="S009", first_name="Emily", last_name="Nguyen", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.5,
         pickup_days=[-2, -6, -9], notes="HARD CASE: ideal on paper, but has picked up 3 extra shifts recently (fairness)."),
    dict(id="S010", first_name="Kevin", last_name="Brooks", role="CNA", certifications=["Dementia Care"],
         units=[AL], max_acuity=1, desired_weekly_hours=32, max_weekly_hours=40, hourly_rate=18.5,
         notes="New hire: qualified and rested but has never worked Memory Care."),
    dict(id="S011", first_name="Maria", last_name="Santos", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=2, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.0,
         notes="HARD CASE (verification): same first name as S001 and shares a household phone with S012."),
    dict(id="S012", first_name="Tom", last_name="Santos", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=2, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.0,
         status="inactive", notes="HARD CASE: left the community; must never be called."),
    dict(id="S013", first_name="Noor", last_name="Haddad", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.5,
         notes="HARD CASE: identical to S014 on every ranking factor. Order must be deliberate (fewer recent pickups, fewer hours, then id)."),
    dict(id="S014", first_name="Omar", last_name="Haddad", role="CNA", certifications=["Dementia Care"],
         units=[MC], max_acuity=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.5,
         notes="HARD CASE: twin of S013 (same skills, hours, rest, pickups)."),
]

# Synthetic identity data. Phone numbers use the 555-01xx fictional range.
# To test with real phones, change these to your own test numbers (see the guide).
for i, s in enumerate(staff, start=1):
    s.setdefault("status", "active")
    s.setdefault("unavailable_days", [])
    s.setdefault("pickup_days", [])
    s["employee_id"] = f"{1000 + i}"
    s["phone"] = f"+1555010{i:04d}"[:12]
    s["date_of_birth"] = f"19{80 + i}-0{(i % 9) + 1}-1{i % 10}"
staff[11]["phone"] = staff[10]["phone"]  # S011 and S012 share a household phone

# Test PINs (synthetic). Only the hash is stored in staff.json; change one with
#   python scripts/testkit.py set-pin S001 1234
PINS = {s["id"]: f"{(int(s['id'][1:]) * 2357) % 10000:04d}" for s in staff}
for s in staff:
    s["pin_hash"] = hash_pin(s["id"], PINS[s["id"]])

# (staff_id, day_offset, (start, end), unit, role)
assignments = [
    # S001 Maria Lopez: regular days, and tomorrow's Memory Care shift she will call off
    *[("S001", d, DAY, MC) for d in (-5, -4, -2, -1)],
    ("S001", 1, DAY, MC),
    ("S001", 3, DAY, MC),
    # S002 James: four evenings in a row, ending 23:00 today
    *[("S002", d, EVE, MC) for d in (-3, -2, -1, 0)],
    # S003 Aisha: 40h already
    *[("S003", d, DAY, MC) for d in (-5, -4, -3, -2)],
    ("S003", -1, EVE, AL),
    # S004 Robert: 56h including a double
    *[("S004", d, DAY, MC) for d in (-5, -4, -3, -2, -1, 0)],
    ("S004", -1, EVE, MC),
    # S005 Priya (LPN)
    *[("S005", d, DAY, SN) for d in (-3, -2, 2)],
    # S006 Daniel
    *[("S006", d, DAY, AL) for d in (-2, -1)],
    # S007 Grace: overlapping shift tomorrow
    *[("S007", d, DAY, AL) for d in (-3, -2, 1)],
    # S008 Luis
    *[("S008", d, DAY, MC) for d in (-3, -2, -1)],
    # S009 Emily
    *[("S009", d, DAY, MC) for d in (-2, -1)],
    # S010 Kevin
    ("S010", -2, DAY, AL),
    # S011 Maria Santos: a night shift that ended this morning
    *[("S011", d, DAY, MC) for d in (-4, -3)],
    ("S011", -1, NIGHT, MC),
    ("S011", 2, DAY, MC),
    # S013 / S014: identical schedules, so they tie on every factor
    *[("S013", d, DAY, MC) for d in (-2, -1)],
    *[("S014", d, DAY, MC) for d in (-2, -1)],
]

ROLE = {s["id"]: s["role"] for s in staff}
ACUITY = {MC: 3, SN: 3, AL: 1}
REQUIRED_CERTS = {MC: ["Dementia Care"], SN: [], AL: []}

shifts = []
for n, (sid, day, (start, end), unit) in enumerate(sorted(assignments, key=lambda a: (a[1], a[2][0], a[0])), start=1):
    shifts.append(dict(
        id=f"SH{n:03d}", day=day, start=start, end=end, unit=unit,
        role=ROLE[sid], required_certifications=REQUIRED_CERTS[unit],
        acuity=ACUITY[unit], assigned_staff_id=sid,
    ))

DATA.mkdir(exist_ok=True)
(DATA / "staff.json").write_text(json.dumps(staff, indent=2))
(DATA / "shifts.json").write_text(json.dumps(shifts, indent=2))
calloff = next(s for s in shifts if s["assigned_staff_id"] == "S001" and s["day"] == 1)
print(f"Wrote {len(staff)} staff and {len(shifts)} shifts to {DATA}")
print("Test PINs: " + ", ".join(f"{k} {v}" for k, v in PINS.items()))
print(f"Demo call-off shift: {calloff['id']} (Maria Lopez, tomorrow {calloff['start']}-{calloff['end']}, {calloff['unit']})")
