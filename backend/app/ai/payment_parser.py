"""Turn OCR text from a UPI screenshot (GPay, PhonePe, Paytm, BHIM, bank apps) into fields.

Rules first, LLM never: the output feeds a financial workflow, so every field
is traceable to a regex match and carries a confidence score.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from app.schemas.billing import ExtractedPayment

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

AMOUNT_RE = re.compile(r"(?:₹|rs\.?|inr|₹)\s*([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)",
                       re.IGNORECASE)
LABELLED_REF_RE = re.compile(
    r"(?:utr(?:\s*(?:no|number))?|upi\s*ref(?:erence)?(?:\s*(?:no|number|id))?|upi\s*transaction\s*id|"
    r"bank\s*reference\s*(?:no|number)?|rrn)\s*[:.#\-]?\s*\n?\s*([A-Z0-9]{10,35})",
    re.IGNORECASE,
)
# OCR often misreads ₹ as ~ % = & F T Z ? -- accept a bare headline number on its own line.
BARE_AMOUNT_LINE_RE = re.compile(r"^\s*[^\w\s]?[~%=&FTZ?zR]?\s*([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.[0-9]{1,2})?|[0-9]{2,6}(?:\.[0-9]{1,2})?)\s*$")
APP_TXN_RE = re.compile(r"transaction\s*id\s*[:.#\-]?\s*\n?\s*([A-Z0-9]{10,35})", re.IGNORECASE)
BARE_UTR_RE = re.compile(r"(?<![0-9])([0-9]{12})(?![0-9])")
VPA_RE = re.compile(r"\b([a-z0-9][a-z0-9.\-_]{1,60}@[a-z][a-z0-9]{1,20})\b", re.IGNORECASE)
PAYEE_RE = re.compile(r"(?:paid\s+(?:successfully\s+)?to|payment\s+to|sent\s+to|to)\b\s*[:\-]?\s*(.*)", re.IGNORECASE)

SUCCESS_WORDS = ("successful", "success", "completed", "paid successfully", "payment done", "money sent")
FAILURE_WORDS = ("failed", "failure", "declined", "unsuccessful", "reversed")
PENDING_WORDS = ("pending", "processing", "in progress", "awaiting")


def _parse_amount(text: str) -> tuple[Decimal | None, float]:
    found = []
    for m in AMOUNT_RE.finditer(text):
        try:
            val = Decimal(m.group(1).replace(",", ""))
        except InvalidOperation:
            continue
        if val > 0:
            found.append(val)
    if not found:
        for line in text.splitlines():
            if m := BARE_AMOUNT_LINE_RE.match(line):
                try:
                    return Decimal(m.group(1).replace(",", "")), 0.6
                except InvalidOperation:
                    continue
        return None, 0.0
    # The headline amount is usually the first and is often repeated.
    best = max(set(found), key=lambda v: (found.count(v), -found.index(v)))
    return best, 0.9 if found.count(best) > 1 or len(set(found)) == 1 else 0.7


def _parse_reference(text: str) -> tuple[str | None, float]:
    if m := LABELLED_REF_RE.search(text):
        return m.group(1).upper(), 0.95
    if m := BARE_UTR_RE.search(text):
        return m.group(1), 0.7
    if m := APP_TXN_RE.search(text):
        return m.group(1).upper(), 0.6  # app-level id, not a bank UTR
    return None, 0.0


def _mk_date(y: int, mo: int, d: int) -> date | None:
    try:
        return date(y if y > 100 else 2000 + y, mo, d)
    except ValueError:
        return None


def _parse_date(text: str) -> tuple[date | None, float]:
    t = text.lower()
    patterns = [
        (r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3})[a-z]*,?\s+(\d{2,4})\b", lambda g: _mk_date(int(g[2]), MONTHS.get(g[1]), int(g[0]))),
        (r"\b([a-z]{3})[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b", lambda g: _mk_date(int(g[2]), MONTHS.get(g[0]), int(g[1]))),
        (r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda g: _mk_date(int(g[0]), int(g[1]), int(g[2]))),
        (r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b", lambda g: _mk_date(int(g[2]), int(g[1]), int(g[0]))),  # Indian d/m/y
    ]
    for pat, build in patterns:
        for m in re.finditer(pat, t):
            g = m.groups()
            try:
                d = build(g)
            except (TypeError, ValueError):
                d = None
            if d:
                return d, 0.85
    return None, 0.0


def _parse_payee(lines: list[str]) -> tuple[str | None, float]:
    for i, line in enumerate(lines):
        m = PAYEE_RE.match(line.strip())
        if not m:
            continue
        rest = m.group(1).strip(" :-")
        if not rest and i + 1 < len(lines):
            rest = lines[i + 1].strip()
        rest = VPA_RE.sub("", rest).strip(" ,:-")
        if rest and not AMOUNT_RE.search(rest) and len(rest) <= 80:
            return rest, 0.8
    return None, 0.0


def _parse_status(text: str) -> tuple[str | None, bool | None]:
    t = text.lower()
    for words, verdict in ((FAILURE_WORDS, False), (PENDING_WORDS, None), (SUCCESS_WORDS, True)):
        for w in words:
            if w in t:
                return w, verdict
    return None, None


def parse_upi_text(text: str) -> tuple[ExtractedPayment, list[str]]:
    text = text or ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    amount, c_amt = _parse_amount(text)
    ref, c_ref = _parse_reference(text)
    paid_on, c_date = _parse_date(text)
    payee, c_payee = _parse_payee(lines)
    vpas = VPA_RE.findall(text)
    status_text, ok = _parse_status(text)

    warnings = []
    if amount is None:
        warnings.append("Amount not found")
    elif c_amt < 0.7:
        warnings.append("Amount read without a currency symbol; confirm it")
    if ref is None:
        warnings.append("Transaction reference (UTR/UPI ref) not found")
    elif c_ref < 0.9:
        warnings.append("Reference was not labelled as UTR/UPI ref; check it")
    if paid_on is None:
        warnings.append("Date not found")
    elif paid_on > date.today():
        warnings.append("Date is in the future")
    if ok is False:
        warnings.append("Screenshot indicates the transaction FAILED or was reversed")
    elif ok is None and status_text:
        warnings.append("Screenshot indicates the transaction is pending")

    return ExtractedPayment(
        amount=amount, reference=ref, paid_on=paid_on, payee=payee,
        payee_vpa=vpas[-1].lower() if vpas else None, status_text=status_text,
        screenshot_indicates_success=ok,
        confidence={"amount": c_amt, "reference": c_ref, "paid_on": c_date, "payee": c_payee},
    ), warnings
