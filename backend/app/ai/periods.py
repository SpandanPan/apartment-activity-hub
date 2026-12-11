"""Resolve natural-language time phrases into date ranges."""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTH_NAMES = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTH_NAMES.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
WORD_NUMS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "twelve": 12}


@dataclass
class Period:
    start: date | None
    end: date | None
    label: str


def month_range(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def parse_period(text: str, today: date | None = None, default: str = "this_month") -> Period:
    today = today or date.today()
    t = text.lower()

    if "last month" in t or "previous month" in t:
        y, m = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
        s, e = month_range(y, m)
        return Period(s, e, f"{calendar.month_name[m]} {y}")
    if m := re.search(r"(?:last|past)\s+(\d+|\w+)\s+months?", t):
        n = int(m.group(1)) if m.group(1).isdigit() else WORD_NUMS.get(m.group(1), 3)
        y, mo = today.year, today.month - (n - 1)
        while mo <= 0:
            mo += 12
            y -= 1
        return Period(date(y, mo, 1), today, f"last {n} months")
    if "this week" in t:
        s = today - timedelta(days=today.weekday())
        return Period(s, s + timedelta(days=6), "this week")
    if "last week" in t:
        s = today - timedelta(days=today.weekday() + 7)
        return Period(s, s + timedelta(days=6), "last week")
    if "this year" in t or "so far" in t:
        return Period(date(today.year, 1, 1), date(today.year, 12, 31), str(today.year))
    if "last year" in t:
        return Period(date(today.year - 1, 1, 1), date(today.year - 1, 12, 31), str(today.year - 1))
    if "tomorrow" in t:
        d = today + timedelta(days=1)
        return Period(d, d, "tomorrow")
    if "today" in t:
        return Period(today, today, "today")
    for word in re.findall(r"[a-z]+", t):
        if word not in MONTH_NAMES or len(word) < 3:
            continue
        if word == "may" and not re.search(r"\b(?:in|of|during|for)\s+may\b|\bmay\s+\d{4}", t):
            continue  # "may" is usually the verb
        mo = MONTH_NAMES[word]
        y = today.year if mo <= today.month else today.year - 1
        if yr := re.search(rf"{word}\s+(\d{{4}})", t):
            y = int(yr.group(1))
        s, e = month_range(y, mo)
        return Period(s, e, f"{calendar.month_name[mo]} {y}")
    if "this month" in t or default == "this_month":
        s, e = month_range(today.year, today.month)
        return Period(s, e, f"{calendar.month_name[today.month]} {today.year}")
    return Period(None, None, "all time")
