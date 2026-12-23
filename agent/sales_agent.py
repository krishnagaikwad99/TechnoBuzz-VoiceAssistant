"""The AI agent: calls Groq, updates memory and controls confirmation."""
import logging
import re
import time

import requests

import config
from agent.lead_extractor import merge_details, parse_reply
from agent.memory import Conversation
from agent.prompts import system_prompt
from utils.validators import FIELDS, NOT_SHARED, missing_required

log = logging.getLogger(__name__)

TEXT = {
    "en": {"confirm": "Let me confirm.", "ask": "Is this correct? Say yes to submit your enquiry.",
           "mobile": "That mobile number does not look right. Please tell me your 10 digit mobile number again."},
    "hi": {"confirm": "मैं जानकारी दोहराती हूँ।", "ask": "क्या यह सही है? पूछताछ भेजने के लिए हाँ कहिए।",
           "mobile": "यह मोबाइल नंबर सही नहीं लग रहा। कृपया 10 अंकों का नंबर दोबारा बताइए।"},
    "mr": {"confirm": "मी माहिती पुन्हा सांगते.", "ask": "हे बरोबर आहे का? चौकशी पाठवण्यासाठी हो म्हणा.",
           "mobile": "हा मोबाईल नंबर बरोबर वाटत नाही. कृपया 10 अंकी नंबर पुन्हा सांगा."},
}
YES = re.compile(r"^\s*(yes|yeah|yep|correct|confirm|submit|sure|ok|okay|हाँ|हां|जी हाँ|सही|हो|होय|बरोबर)(?=[\s,.!।]|$)", re.I)
NO = re.compile(r"(?<!\w)(no|not|wrong|don't|change|wait|नहीं|मत|गलत|नाही|नको|चूक)(?=[\s,.!।]|$)", re.I)


class AgentError(Exception):
    """A problem that can be shown to the user."""


def call_groq(messages: list) -> dict:
    key = config.groq_api_key()
    if not key:
        raise AgentError("GROQ_API_KEY is missing. Add it to the .env file and restart the app.")
    last = "no model configured"
    for model in config.chat_models():
        body = {"model": model, "messages": messages, "temperature": 0.3, "max_completion_tokens": 1500,
                "response_format": {"type": "json_object"}}
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"
        for attempt in range(2):
            try:
                res = requests.post(f"{config.groq_base_url()}/chat/completions", json=body,
                                    headers={"Authorization": f"Bearer {key}"}, timeout=30)
            except requests.RequestException:
                last = "network problem, check your internet"
                break
            if res.status_code == 401:
                raise AgentError("Groq rejected the API key. Check GROQ_API_KEY in .env.")
            if res.status_code == 429:
                wait = float(res.headers.get("retry-after", 30) or 30)
                last = "Groq rate limit reached, wait a minute and try again"
                if attempt == 0 and wait <= 8:
                    time.sleep(wait)
                    continue
                break
            if not res.ok:
                last = f"Groq error {res.status_code} with model {model}"
                log.warning("%s: %s", last, res.text[:300])
                continue
            try:
                return parse_reply(res.json()["choices"][0]["message"]["content"])
            except (ValueError, KeyError, IndexError, TypeError):
                last = f"unreadable answer from {model}"
    raise AgentError(f"AI is unavailable: {last}.")


def confirmation_text(lead: dict, language: str) -> str:
    parts = []
    for key, label in FIELDS.items():
        value = lead.get(key, NOT_SHARED)
        if key == "mobile_number":
            value = " ".join(value)
        parts.append(f"{label}: {value}")
    return f"{TEXT[language]['confirm']} {'. '.join(parts)}. {TEXT[language]['ask']}"


def respond(convo: Conversation, message: str, language: str) -> tuple[str, bool]:
    """Handle one customer turn. Returns (reply, submit_now)."""
    history = [{"role": m["role"], "content": m["content"]} for m in convo.messages[-20:]]
    out = call_groq([{"role": "system", "content": system_prompt(convo.lead, convo.awaiting_confirmation, language)},
                     *history, {"role": "user", "content": message}])
    before = convo.snapshot()
    convo.lead, bad_mobile = merge_details(convo.lead, out.get("details"))
    convo.summary = str(out.get("summary") or convo.summary)[:600]
    if out.get("interest") in ("low", "medium", "high"):
        convo.interest = out["interest"]

    reply, submit = out["reply"].strip(), False
    changed = before != convo.snapshot()
    complete = not missing_required(convo.lead) and all(convo.lead.get(f) for f in FIELDS)

    if bad_mobile:
        reply, convo.awaiting_confirmation = TEXT[language]["mobile"], False
    elif complete and not convo.already_submitted():
        agreed = not NO.search(message) and (out.get("confirmed") is True or bool(YES.search(message)))
        if convo.awaiting_confirmation and not changed and agreed:
            submit = True
        elif changed or not convo.awaiting_confirmation:
            reply = confirmation_text(convo.lead, language)
            convo.awaiting_confirmation = True
    convo.add("user", message)
    convo.add("assistant", reply)
    return reply, submit
