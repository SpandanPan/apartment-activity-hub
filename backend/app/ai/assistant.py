"""Parent and coach assistants.

Architecture: question -> intent + slots (child, activity, period) -> grounded tool
-> structured data -> answer text. With an LLM configured, the LLM picks tools
via function calling and phrases the answer, but numbers still come only from
tool output (the system prompt forbids anything else, and we return the raw
tool data alongside so the UI can render it).
"""

import json
import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import tools as T
from app.ai.llm import LLMUnavailable, chat, llm_enabled
from app.ai.periods import Period, parse_period
from app.models import Activity, CoachProfile, User

WORD_NUMS = {"two": 2, "three": 3, "four": 4, "five": 5}


@dataclass
class AssistantAnswer:
    answer: str
    intent: str
    data: dict = field(default_factory=dict)
    source: str = ""
    period: str | None = None
    used_llm: bool = False

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _has(q: str, *words: str) -> bool:
    return any(re.search(rf"\b{re.escape(w)}", q) for w in words)


def _detect_activity(db: Session, q: str) -> str | None:
    for name in db.scalars(select(Activity.name)):
        if re.search(rf"\b{re.escape(name.lower())}", q):
            return name
    return None


# --------------------------------------------------------------------- parent
PARENT_INTENTS = [
    ("cancelled_classes", ("cancel",)),
    ("pending_payments", ("pending pay", "pending fee", "due", "owe", "unpaid", "outstanding", "pending")),
    ("spending", ("spend", "spent", "expenditure", "how much did i pay", "how much have i paid", "cost")),
    ("remaining_classes", ("remaining", "left", "balance class")),
    ("upcoming_classes", ("next", "upcoming", "when is", "schedule")),
    ("progress", ("progress", "level", "skill", "assessment")),
    ("monthly_summary", ("summary", "report", "overview")),
    ("attendance_summary", ("attend", "attendance", "missed", "absent", "present", "how many classes")),
]


def _d(iso: str) -> str:
    """'2026-12-15' -> '15 Dec'."""
    try:
        return date.fromisoformat(iso).strftime("%d %b").lstrip("0")
    except (TypeError, ValueError):
        return str(iso)


def _pct(v) -> str:
    return f"{v:g}%" if v is not None else ""


def _parent_intent(q: str) -> str:
    for intent, words in PARENT_INTENTS:
        if _has(q, *words):
            return intent
    return "attendance_summary"


def _fmt_parent(intent: str, data: dict, period: Period) -> str:
    rows = data.get("rows", [])
    if intent == "attendance_summary":
        if not rows:
            return f"No enrolled activities found for {period.label}."
        parts = []
        for r in rows:
            pct = f", {_pct(r['attendance_pct'])} attendance" if r["attendance_pct"] is not None else ""
            extra = f"; {r['cancelled']} cancelled by coach" if r["cancelled"] else ""
            extra += f"; {r['unmarked']} not yet marked" if r["unmarked"] else ""
            parts.append(f"{r['child']} attended {r['present']} of {r['conducted']} conducted {r['activity']} "
                         f"classes in {period.label}{pct} ({r['absent']} absent, {r['excused']} excused{extra}).")
        return " ".join(parts)
    if intent == "remaining_classes":
        if not rows:
            return "No active enrollments found."
        return " ".join(
            f"{r['child']}: {r['remaining']} {r['activity']} classes remaining "
            + ("in the current package." if r["basis"] == "package" else "scheduled for the rest of this month.")
            for r in rows)
    if intent == "pending_payments":
        if not rows:
            return "Nothing is pending. All fees are paid."
        lines = [f"₹{r['balance']:,.0f} for {r['child']}'s {r['description']} (due {_d(r['due_date'])}"
                 + (", overdue" if r["overdue"] else "")
                 + (f", ₹{r['awaiting_coach_confirmation']:,.0f} awaiting coach confirmation" if r["awaiting_coach_confirmation"] else "")
                 + ")" for r in rows]
        return f"₹{data['total_due']:,.0f} is pending: " + "; ".join(lines) + "."
    if intent == "upcoming_classes":
        if not rows:
            return "No upcoming classes are scheduled."
        r = rows[0]
        more = f" After that: " + "; ".join(f"{x['child']} {x['activity']} on {_d(x['date'])}" for x in rows[1:4]) + "." if len(rows) > 1 else ""
        return (f"Next: {r['child']}'s {r['activity']} class on {_d(r['date'])}"
                + (f" at {r['start_time']}" if r["start_time"] else "")
                + (f" ({r['venue']})" if r.get("venue") else "") + "." + more)
    if intent == "spending":
        if not data["total"]:
            return f"No confirmed payments in {period.label}."
        split = ", ".join(f"{k} ₹{v:,.0f}" for k, v in data["by_activity"].items())
        return f"You spent ₹{data['total']:,.0f} in {period.label} ({split}). Only coach-confirmed payments are counted."
    if intent == "cancelled_classes":
        if not rows:
            return f"No classes were cancelled in {period.label}."
        return f"{len(rows)} class(es) cancelled in {period.label}: " + "; ".join(
            f"{r['activity']} on {_d(r['date'])}" + (f" ({r['reason']})" if r["reason"] else "") for r in rows) + "."
    if intent == "progress":
        if not rows:
            return f"No progress assessments recorded for {period.label}."
        latest: dict[tuple, dict] = {}
        for r in rows:
            latest[(r["child"], r["activity"])] = r
        return " ".join(
            f"{r['child']} – {r['activity']}: {r['level'] or 'assessed'} on {_d(r['date'])}"
            + (f", score {r['score']}" if r["score"] is not None else "")
            + (f". Working on: {', '.join(r['skills_pending'])}" if r["skills_pending"] else "")
            + (f". Next assessment {_d(r['next_assessment'])}" if r["next_assessment"] else "") + "."
            for r in latest.values())
    return json.dumps(data)


def _run_parent_tool(intent: str, scope: T.ParentScope, period: Period, db: Session, user: User) -> dict:
    if intent == "attendance_summary":
        return T.attendance_summary(scope, period)
    if intent == "remaining_classes":
        return T.remaining_classes(scope)
    if intent == "pending_payments":
        return T.pending_payments(scope)
    if intent == "upcoming_classes":
        return T.upcoming_classes(scope)
    if intent == "spending":
        return T.spending(scope, period)
    if intent == "cancelled_classes":
        return T.cancelled_classes(scope, period)
    if intent == "progress":
        return T.progress(scope, period)
    raise ValueError(intent)


def ask_parent(db: Session, user: User, question: str, child_id: str | None = None,
               today: date | None = None) -> AssistantAnswer:
    today = today or date.today()
    q = question.lower()
    activity = _detect_activity(db, q)
    scope = T.ParentScope(db, user, child_id, activity, today)
    if not child_id:  # "how is Aarav doing in swimming" -> narrow to Aarav
        named = [c for c in scope.children if c.full_name.split()[0].lower() in q]
        if named:
            scope.children = named

    if llm_enabled():
        try:
            return _ask_with_llm(db, user, question, scope, None, today)
        except LLMUnavailable:
            pass

    intent = _parent_intent(q)
    if intent == "monthly_summary":
        from app.ai.report_generator import monthly_report  # noqa: PLC0415

        period = parse_period(q, today)
        reports = [monthly_report(db, c, period.start.year, period.start.month, today) for c in scope.children]
        return AssistantAnswer(" ".join(r["narrative"] for r in reports) or "No children found.", intent,
                               {"reports": reports}, "monthly_report", period.label)
    default = "all_time" if intent in ("progress",) else "this_month"
    period = parse_period(q, today, default=default)
    data = _run_parent_tool(intent, scope, period, db, user)
    return AssistantAnswer(_fmt_parent(intent, data, period), intent, data, f"tool:{intent}", period.label)


# ---------------------------------------------------------------------- coach
COACH_INTENTS = [
    ("reminder_draft", ("draft", "remind", "reminder", "message to parents")),
    ("attendance_sheet", ("attendance sheet", "prepare", "roster", "register")),
    ("absence_streaks", ("consecutive", "in a row", "streak", "missed")),
    ("unpaid", ("haven't paid", "have not paid", "not paid", "unpaid", "pending", "dues", "owe", "outstanding")),
    ("revenue", ("revenue", "earn", "income", "collected", "received", "how much")),
    ("attendance", ("attend", "attendance", "present", "how many students")),
]


def ask_coach(db: Session, user: User, coach: CoachProfile, question: str, today: date | None = None) -> AssistantAnswer:
    today = today or date.today()
    q = question.lower()
    if llm_enabled():
        try:
            return _ask_with_llm(db, user, question, None, coach, today)
        except LLMUnavailable:
            pass
    intent = next((i for i, words in COACH_INTENTS if _has(q, *words)), "attendance")
    period = parse_period(q, today)

    if intent == "unpaid":
        explicit = parse_period(q, today, default="none")
        data = T.coach_unpaid(db, coach, explicit if explicit.start else None, today)
        if not data["rows"]:
            text = "Everyone is paid up."
        else:
            text = (f"{len(data['rows'])} unpaid invoice(s), ₹{data['total_outstanding']:,.0f} outstanding: "
                    + "; ".join(f"{r['child']} ({', '.join(r['parents']) or 'no parent linked'}) ₹{r['balance']:,.0f} "
                                f"for {r['description']}" + (" – parent reported payment, please verify"
                                                              if r["awaiting_your_confirmation"] else "")
                                for r in data["rows"]) + ".")
    elif intent == "attendance":
        if "week" not in q and "month" not in q and not any(m in q for m in ("jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec")):
            period = parse_period("this week", today)
        data = T.coach_attendance(db, coach, period)
        text = (f"{period.label.capitalize()}: {data['sessions_conducted']} sessions conducted, "
                f"{data['unique_students_present']} students attended at least once, "
                f"{data['present_marks']} of {data['attendance_marks']} marks present"
                + (f" ({_pct(data['attendance_pct'])})" if data["attendance_pct"] is not None else "")
                + (f". {data['sessions_unmarked']} past session(s) still need attendance." if data["sessions_unmarked"] else "."))
    elif intent == "absence_streaks":
        m = re.search(r"(\d+|two|three|four|five)\s+(?:consecutive|classes|sessions|in a row)", q)
        n = (int(m.group(1)) if m.group(1).isdigit() else WORD_NUMS[m.group(1)]) if m else 3
        data = T.coach_absence_streaks(db, coach, n)
        text = ("No students have missed " f"{n}+ classes in a row." if not data["rows"] else
                f"{len(data['rows'])} student(s) missed {n}+ consecutive classes: "
                + "; ".join(f"{r['child']} ({r['batch']}, {r['consecutive_missed']})" for r in data["rows"]) + ".")
        period = None
    elif intent == "revenue":
        data = T.coach_revenue(db, coach, period)
        text = (f"₹{data['received']:,.0f} confirmed in {period.label} from {data['payments']} payment(s)"
                + (f". ₹{data['awaiting_confirmation']:,.0f} across {data['awaiting_confirmation_count']} "
                   "payment(s) is waiting for your confirmation." if data["awaiting_confirmation_count"] else "."))
    elif intent == "attendance_sheet":
        day = T.tomorrow(today) if "tomorrow" in q else today
        data = T.coach_attendance_sheet(db, coach, day)
        text = (f"No classes on {day:%d %b}." if not data["sessions"] else
                " ".join(f"{s['batch']} {s['start_time'] or ''} on {day:%d %b}: {len(s['students'])} students "
                         f"({', '.join(x['name'] for x in s['students'])})." for s in data["sessions"]))
        period = None
    else:  # reminder_draft
        data = T.coach_reminder_draft(db, coach, today)
        text = (f"Drafted {len(data['drafts'])} payment reminder(s). Review them before sending."
                if data["drafts"] else "No reminders needed: nothing is outstanding that parents haven't already reported.")
        period = None
    return AssistantAnswer(text, intent, data, f"tool:{intent}", period.label if period else None)


# ------------------------------------------------------------------------ LLM
SYSTEM = (
    "You are the Apartment Activity Hub assistant for {role}s. Today is {today}. "
    "Answer ONLY from tool results. Never invent or estimate numbers, dates or names; if the tools "
    "return nothing relevant, say so. Amounts are Indian rupees. Be brief: one to three sentences."
)

PERIOD_PARAM = {"type": "string", "description": "Natural-language period, e.g. 'this month', 'November', 'last 3 months'"}
PARENT_TOOLS = {
    "attendance_summary": "Classes conducted/attended/missed/cancelled per child and activity in a period",
    "remaining_classes": "Remaining classes in each child's current package",
    "pending_payments": "Unpaid invoices and amounts due",
    "upcoming_classes": "Next scheduled classes",
    "spending": "Confirmed amount paid in a period, split by activity",
    "cancelled_classes": "Classes cancelled by coaches in a period",
    "progress": "Skill levels and assessments",
}
COACH_TOOLS = {
    "unpaid": "Students/parents with unpaid invoices",
    "attendance": "Sessions and attendance in a period",
    "absence_streaks": "Students who missed N consecutive classes",
    "revenue": "Payments confirmed in a period",
    "attendance_sheet": "Student list for classes on a date ('today' or 'tomorrow')",
    "reminder_draft": "Draft payment reminder messages (does not send)",
}


def _tool_specs(names: dict[str, str]) -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": d, "parameters": {
        "type": "object", "properties": {"period": PERIOD_PARAM, "n": {"type": "integer"}}}}}
        for n, d in names.items()]


def _ask_with_llm(db: Session, user: User, question: str, scope: T.ParentScope | None,
                  coach: CoachProfile | None, today: date) -> AssistantAnswer:
    role = "coach" if coach else "parent"
    specs = _tool_specs(COACH_TOOLS if coach else PARENT_TOOLS)
    msgs = [{"role": "system", "content": SYSTEM.format(role=role, today=today.isoformat())},
            {"role": "user", "content": question}]
    collected: dict = {}
    last_intent = "llm"
    for _ in range(4):
        msg = chat(msgs, specs)
        calls = msg.get("tool_calls") or []
        if not calls:
            return AssistantAnswer(msg.get("content") or "", last_intent, collected, "llm+tools", used_llm=True)
        msgs.append(msg)
        for call in calls:
            name = call["function"]["name"]
            args = json.loads(call["function"].get("arguments") or "{}")
            period = parse_period(args.get("period") or "", today)
            if coach:
                result = _coach_tool(db, coach, name, period, args, today)
            else:
                result = _run_parent_tool(name, scope, period, db, user) if name in PARENT_TOOLS else {"error": "unknown tool"}
            collected[name] = result
            last_intent = name
            msgs.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, default=str)})
    raise LLMUnavailable("Tool loop did not converge")


def _coach_tool(db: Session, coach: CoachProfile, name: str, period: Period, args: dict, today: date) -> dict:
    if name == "unpaid":
        return T.coach_unpaid(db, coach, period if args.get("period") else None, today)
    if name == "attendance":
        return T.coach_attendance(db, coach, period)
    if name == "absence_streaks":
        return T.coach_absence_streaks(db, coach, int(args.get("n") or 3))
    if name == "revenue":
        return T.coach_revenue(db, coach, period)
    if name == "attendance_sheet":
        return T.coach_attendance_sheet(db, coach, T.tomorrow(today) if "tomorrow" in (args.get("period") or "") else today)
    if name == "reminder_draft":
        return T.coach_reminder_draft(db, coach, today)
    return {"error": "unknown tool"}
