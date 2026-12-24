"""Technobuzz AI Voice Sales Agent. Run with: streamlit run app.py"""
import base64
import hashlib
from html import escape

import streamlit as st

import config
from agent.memory import GREETING, Conversation
from agent.sales_agent import AgentError, respond
from integrations.n8n_client import WebhookError, submit_lead
from utils.validators import FIELDS, NOT_SHARED, classify, missing_required, normalize_mobile
from voice.call_mode import call_widget
from voice.speech_to_text import SpeechError, transcribe
from voice.text_to_speech import synthesize

st.set_page_config(page_title="Technobuzz AI Sales Agent", page_icon="🎙️", layout="wide")
st.markdown("""<style>
.block-container{padding-top:3.5rem;max-width:1150px}
.hero{background:linear-gradient(120deg,#14213d,#1f3a6e);color:#fff;border-radius:16px;padding:18px 24px;margin-bottom:12px}
.hero h1{color:#fff;font-size:1.6rem;margin:0;padding:0}.hero p{margin:4px 0 0;opacity:.85}
.state{border-radius:999px;display:inline-block;padding:4px 14px;font-weight:600;background:#fff1e6;color:#9a3d00}
[data-testid="stAudioInput"]{border:2px solid #e85d04;border-radius:14px;padding:6px}
</style>
<div class="hero"><h1>Technobuzz Systems</h1><p>AI Voice Sales Assistant</p></div>""", unsafe_allow_html=True)

state = st.session_state
state.setdefault("convo", Conversation())
state.setdefault("audio", None)
state.setdefault("autoplay", False)
state.setdefault("turn", 0)
state.setdefault("heard", "")
state.setdefault("notice", None)
state.setdefault("call_handled", 0)
state.setdefault("call_audio", None)
convo: Conversation = state.convo


def speak(text: str, language: str) -> None:
    with st.spinner("🔊 Preparing voice..."):
        state.audio = synthesize(text, config.LANGUAGES[language]["voice"])
    state.autoplay = state.audio is not None
    if state.audio is None and state.notice is None:
        state.notice = ("warning", "Voice playback is unavailable right now. Please read the reply.")


def send_to_n8n() -> str:
    try:
        with st.spinner("Sending your enquiry..."):
            payload = submit_lead(convo)
    except WebhookError as error:
        state.notice = ("error", str(error))
        return "Sorry, your enquiry is not saved yet. Please use the submit button to try again."
    state.notice = ("success", f"Enquiry saved. Lead ID {payload['lead_id']} ({payload['lead_status']}).")
    return f"Thank you. Your enquiry is submitted. Your reference number is {payload['lead_id']}."


def handle(message: str, language: str) -> None:
    try:
        with st.spinner("⏳ Processing..."):
            reply, submit = respond(convo, message, config.LANGUAGES[language]["code"])
    except AgentError as error:
        state.notice = ("error", str(error))
        return
    if submit:
        reply = send_to_n8n()
        convo.messages[-1]["content"] = reply
    speak(reply, language)


def call_turn(utterance: dict, language: str) -> None:
    """One turn of the hands-free call. An empty recording means the call just started."""
    state.notice, state.audio = None, None
    if not utterance["audio"]:
        speak(convo.messages[-1]["content"], "English" if len(convo.messages) == 1 else language)
    else:
        try:
            with st.spinner("👂 Listening to your recording..."):
                text = transcribe(base64.b64decode(utterance["audio"]), config.LANGUAGES[language]["code"])
        except SpeechError as error:
            state.notice = ("warning", str(error))
        else:
            handle(text, language)
    # The call box plays this itself, so the normal audio player stays empty.
    state.call_audio, state.audio, state.autoplay = state.audio, None, False
    state.call_handled = utterance["id"]


def reset() -> None:
    for key in ("convo", "audio", "autoplay", "heard", "notice", "call_handled", "call_audio"):
        state.pop(key, None)
    state.turn += 1


with st.sidebar:
    st.header("Settings")
    language = st.selectbox("Language", list(config.LANGUAGES))
    st.button("🔄 New conversation", on_click=reset, use_container_width=True)
    st.subheader("Integration status")
    st.write("✅ Groq key set" if config.groq_api_key() else "❌ Groq key missing")
    st.write("✅ n8n webhook set" if config.webhook_url() else "⏳ n8n integration pending")
    st.caption("“Set” means configured, not yet tested.")

chat_col, lead_col = st.columns([3, 2], gap="large")

with chat_col:
    utterance = call_widget(f"call_{convo.lead_id}", state.call_handled, state.call_audio)
    with st.expander("Record one message manually instead"):
        recording = st.audio_input("Record your message", key=f"mic_{state.turn}")
    typed = st.chat_input("Or type your message", max_chars=1000, key="typed")
    if utterance and utterance["id"] != state.call_handled:
        call_turn(utterance, language)
        st.rerun()
    if recording is not None:
        audio = recording.getvalue()
        digest = hashlib.sha256(audio).hexdigest()
        if digest != state.heard:
            state.heard, state.notice, state.audio = digest, None, None
            try:
                with st.spinner("👂 Listening to your recording..."):
                    text = transcribe(audio, config.LANGUAGES[language]["code"])
            except SpeechError as error:
                state.notice = ("error", str(error))
            else:
                handle(text, language)
            state.turn += 1  # fresh recorder for the next turn
            st.rerun()
    if typed and typed.strip():
        state.notice, state.audio = None, None
        handle(typed.strip(), language)
        st.rerun()

    if state.notice:
        getattr(st, state.notice[0])(state.notice[1])
    if len(convo.messages) == 1 and state.audio is None:
        if st.button("▶️ Hear the greeting"):
            speak(GREETING, "English")
            st.rerun()
    if state.audio:
        st.caption("🔊 Assistant voice reply")
        st.audio(state.audio, format="audio/mp3", autoplay=state.autoplay)
        state.autoplay = False
    with st.container(height=430):
        for message in convo.messages:
            with st.chat_message(message["role"]):
                if message["role"] == "user":
                    st.text(message["content"])
                else:
                    st.write(message["content"])

with lead_col:
    st.subheader("Customer information")
    with st.container(border=True):
        for key, label in FIELDS.items():
            value = escape(convo.lead.get(key, "—"))
            st.markdown(f"<small>{label}</small><br><b>{value}</b>", unsafe_allow_html=True)
    if convo.lead:
        status = classify(convo.lead, convo.interest)
        icon = {"Hot": "🔥", "Warm": "🌤️", "Cold": "❄️"}[status]
        st.info(f"{icon} Lead qualification: **{status}** (automatic estimate)")
    with st.expander("✏️ Correct details"):
        with st.form(f"edit_{convo.lead_id}_{hashlib.md5(convo.snapshot().encode()).hexdigest()}"):
            values = {k: st.text_input(label, convo.lead.get(k, ""), max_chars=600) for k, label in FIELDS.items()}
            if st.form_submit_button("Save changes"):
                mobile = normalize_mobile(values["mobile_number"])
                if values["mobile_number"].strip() and not mobile:
                    st.error("Enter a valid 10 digit mobile number.")
                else:
                    values["mobile_number"] = mobile
                    convo.lead = {k: v.strip() for k, v in values.items() if v.strip()}
                    convo.awaiting_confirmation = False
                    st.rerun()
    missing = missing_required(convo.lead)
    if missing:
        st.caption("Needed before submitting: " + ", ".join(FIELDS[m] for m in missing))
    elif convo.already_submitted():
        st.success("This enquiry is submitted.")
    else:
        empty = [FIELDS[k] for k in FIELDS if not convo.lead.get(k)]
        if empty:
            st.caption(f"Will be saved as '{NOT_SHARED}': " + ", ".join(empty))
    agree = st.checkbox("The customer confirms these details are correct",
                        key=f"agree_{hashlib.md5((convo.lead_id + convo.snapshot()).encode()).hexdigest()}")
    if st.button("✅ Submit enquiry", type="primary", use_container_width=True,
                 disabled=bool(missing) or not agree or convo.already_submitted()):
        reply = send_to_n8n()
        convo.add("assistant", reply)
        speak(reply, "English")
        st.rerun()
