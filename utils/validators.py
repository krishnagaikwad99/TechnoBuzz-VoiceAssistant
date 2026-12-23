"""Field rules and lead classification."""
import re

FIELDS = {
    "customer_name": "Customer Name",
    "mobile_number": "Mobile Number",
    "company_name": "Company Name",
    "required_service": "Required Service",
    "project_requirements": "Project Requirements",
    "estimated_budget": "Estimated Budget",
    "expected_timeline": "Expected Timeline",
}
REQUIRED = ["customer_name", "mobile_number", "required_service", "project_requirements"]
NOT_SHARED = "Not shared"


def normalize_mobile(value: str) -> str:
    """Return a 10 digit Indian mobile number, or '' if invalid."""
    text = str(value or "").strip()
    if re.search(r"[^\d\s+\-()]", text):
        return ""
    digits = "".join(str(int(c)) for c in text if c.isdecimal())  # also handles Devanagari digits
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else ""


def missing_required(lead: dict) -> list[str]:
    return [f for f in REQUIRED if not lead.get(f) or lead[f] == NOT_SHARED]


def to_rupees(text: str) -> float:
    s = str(text).lower().replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)\s*(crores?|cr\b|lakhs?|lacs?|l\b|thousand|k\b)?", s)
    if not match:
        return 0
    unit = match.group(2) or ""
    factor = 1e7 if unit.startswith("cr") else 1e5 if unit.startswith("l") else 1e3 if unit in ("k", "thousand") else 1
    return float(match.group(1)) * factor


def timeline_days(text: str):
    s = str(text).lower()
    if re.search(r"urgent|immediate|asap|as soon", s):
        return 7
    number = re.search(r"\d+", s)
    n = int(number.group()) if number else 1
    for word, days in (("day", 1), ("week", 7), ("month", 30), ("year", 365)):
        if word in s:
            return n * days
    return None


def classify(lead: dict, interest: str = "medium") -> str:
    """Hot / Warm / Cold from readiness, budget, timeline and interest. A guide, not a sales decision."""
    score = 0
    if len(lead.get("project_requirements", "")) >= 30:  # readiness
        score += 2
    elif lead.get("project_requirements"):
        score += 1
    if to_rupees(lead.get("estimated_budget", "")) > 0:  # budget clarity
        score += 2
    days = timeline_days(lead.get("expected_timeline", ""))  # urgency
    if days is not None:
        score += 2 if days <= 90 else 1
    score += {"high": 2, "medium": 1}.get(interest, 0)
    return "Hot" if score >= 7 else "Warm" if score >= 4 else "Cold"
