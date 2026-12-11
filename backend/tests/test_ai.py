from datetime import date

from app.ai.periods import parse_period

API = "/api/v1"


def ask(client, h, q, role="parent", **kw):
    r = client.post(f"{API}/ai/{role}/query", headers=h, json={"question": q, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_periods():
    today = date(2026, 12, 11)
    assert parse_period("in November", today).start == date(2026, 11, 1)
    assert parse_period("last month", today).label == "November 2026"
    assert parse_period("this year", today).start == date(2026, 1, 1)
    assert parse_period("last 3 months", today).start == date(2026, 10, 1)
    assert parse_period("may I know my dues", today, default="none").start is None
    assert parse_period("in May", today).start == date(2026, 5, 1)


def test_parent_attendance_matches_records(client, ids, parent):
    a = ask(client, parent, "How many football classes did Aarav attend last month?")
    assert a["intent"] == "attendance_summary" and a["source"] == "tool:attendance_summary"
    row = a["data"]["rows"][0]
    assert row["activity"] == "Football" and row["child"] == "Aarav Sharma"
    assert row["present"] + row["absent"] + row["excused"] + row["unmarked"] == row["conducted"]
    assert f"attended {row['present']} of {row['conducted']}" in a["answer"]


def test_parent_pending_and_remaining(client, parent):
    a = ask(client, parent, "What payments are pending?")
    assert a["intent"] == "pending_payments" and a["data"]["total_due"] == 4500.0
    r = ask(client, parent, "How many swimming classes are remaining?")
    assert r["intent"] == "remaining_classes" and r["data"]["rows"][0]["basis"] == "package"


def test_parent_other_intents(client, parent):
    assert ask(client, parent, "When is the next swimming class?")["intent"] == "upcoming_classes"
    spend = ask(client, parent, "How much did I spend on extracurricular activities over the last 3 months?")
    assert spend["intent"] == "spending" and spend["data"]["total"] == 6900.0
    canc = ask(client, parent, "Which classes were cancelled this month?")
    assert canc["intent"] == "cancelled_classes"
    prog = ask(client, parent, "What level is Aarav at in swimming?")
    assert prog["intent"] == "progress" and "Level 2" in prog["answer"]


def test_parent_cannot_scope_to_other_child(client, ids, other_parent):
    r = client.post(f"{API}/ai/parent/query", headers=other_parent,
                    json={"question": "attendance", "child_id": ids["aarav_id"]})
    assert r.status_code == 404


def test_coach_queries(client, coach):
    unpaid = ask(client, coach, "Which parents haven't paid?", role="coach")
    assert unpaid["intent"] == "unpaid" and unpaid["data"]["total_outstanding"] == 5000.0
    streak = ask(client, coach, "Which students have missed three consecutive classes?", role="coach")
    assert streak["intent"] == "absence_streaks"
    rev = ask(client, coach, "How much revenue did I generate last month?", role="coach")
    assert rev["intent"] == "revenue" and rev["data"]["received"] == 3000.0
    sheet = ask(client, coach, "Prepare tomorrow's attendance sheet", role="coach")
    assert sheet["intent"] == "attendance_sheet"
    drafts = ask(client, coach, "Draft a payment reminder for parents", role="coach")
    assert drafts["intent"] == "reminder_draft" and drafts["data"]["drafts"]
    assert "Nothing has been sent" in drafts["data"]["note"]


def test_monthly_report(client, ids, parent):
    today = date.today()
    r = client.post(f"{API}/ai/reports/monthly", headers=parent,
                    json={"year": today.year, "month": today.month, "child_id": ids["aarav_id"]}).json()[0]
    assert r["child"] == "Aarav Sharma" and {a["activity"] for a in r["activities"]} == {"Football", "Swimming"}
    swim = next(a for a in r["activities"] if a["activity"] == "Swimming")
    assert swim["current_level"] == "Level 2" and "Basic kicking" in swim["skills_achieved"]
    assert r["narrative"].startswith(f"{today:%B %Y} for Aarav")
