"""Send a confirmed lead to the n8n webhook."""
from datetime import datetime, timedelta, timezone

import requests

import config
from agent.memory import Conversation
from utils.validators import FIELDS, NOT_SHARED, classify, missing_required, normalize_mobile

IST = timezone(timedelta(hours=5, minutes=30))


class WebhookError(Exception):
    pass


def build_payload(convo: Conversation) -> dict:
    payload = {"lead_id": convo.lead_id}
    payload.update({key: convo.lead.get(key) or NOT_SHARED for key in FIELDS})
    payload["lead_status"] = classify(convo.lead, convo.interest)
    payload["conversation_summary"] = convo.summary or (
        f"{payload['customer_name']} needs {payload['required_service']}: {payload['project_requirements']}")
    payload["created_at"] = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    return payload


def submit_lead(convo: Conversation) -> dict:
    """Returns the payload only if n8n confirms that the row was saved."""
    if missing_required(convo.lead) or not normalize_mobile(convo.lead.get("mobile_number", "")):
        raise WebhookError("Name, valid mobile number, service and requirements are needed first.")
    if convo.already_submitted():
        raise WebhookError("This enquiry has already been submitted.")
    url = config.webhook_url()
    if not url:
        raise WebhookError("n8n integration is pending: N8N_WEBHOOK_URL is not set. The lead was NOT saved.")
    payload = build_payload(convo)
    try:
        res = requests.post(url, json=payload, timeout=30)
    except requests.Timeout:
        raise WebhookError("n8n did not answer in time. Check the Google Sheet, then try again.") from None
    except requests.RequestException:
        raise WebhookError("Could not reach n8n. Check the internet and the webhook URL. The lead was NOT saved.") from None
    try:
        data = res.json()
    except ValueError:
        data = {}
    if not res.ok or not isinstance(data, dict) or data.get("success") is not True:
        hint = " Is the workflow published, and is this the Production URL?" if res.status_code == 404 else ""
        reason = data.get("error") if isinstance(data, dict) else None
        raise WebhookError(f"n8n did not save the lead (HTTP {res.status_code}). {reason or ''}{hint}")
    convo.submitted_snapshot = convo.snapshot()
    convo.awaiting_confirmation = False
    return payload
