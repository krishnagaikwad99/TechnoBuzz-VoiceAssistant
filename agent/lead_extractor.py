"""Turn the model's JSON into safe, validated lead data."""
import json
import re

from utils.validators import FIELDS, normalize_mobile


def parse_reply(text: str) -> dict:
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        raise ValueError("AI reply was not JSON")
    data = json.loads(match.group())
    if not isinstance(data, dict) or not isinstance(data.get("reply"), str) or not data["reply"].strip():
        raise ValueError("AI reply had no text")
    return data


def merge_details(lead: dict, details) -> tuple[dict, bool]:
    """Returns (updated lead, True if an invalid mobile number was given)."""
    updated, bad_mobile = dict(lead), False
    if not isinstance(details, dict):
        return updated, bad_mobile
    for key in FIELDS:
        value = details.get(key)
        if value is None or isinstance(value, (dict, list)):
            continue
        value = str(value).strip()[:600]
        if not value or value.lower() in ("null", "none", "unknown", "n/a"):
            continue
        if key == "mobile_number":
            mobile = normalize_mobile(value)
            if mobile:
                updated[key] = mobile
            else:
                bad_mobile = True
                updated.pop(key, None)
        else:
            updated[key] = value
    return updated, bad_mobile
