"""Offline tests with fake Groq and n8n responses. Run: python -m unittest -v"""
import io
import json
import os
import unittest
import wave
from unittest import mock

import requests
from streamlit.testing.v1 import AppTest

from agent import sales_agent
from agent.memory import Conversation
from integrations.n8n_client import WebhookError, submit_lead
from utils.validators import classify, normalize_mobile
from voice.speech_to_text import SpeechError, check_audio

FULL = {"customer_name": "Test User", "mobile_number": "9876543210", "company_name": "Test Co",
        "required_service": "ERP Software Development", "project_requirements": "Billing and inventory for three shops",
        "estimated_budget": "3 lakh", "expected_timeline": "2 months"}


class Response:
    def __init__(self, status, data):
        self.status_code, self.ok, self.data, self.headers, self.text = status, status < 400, data, {}, str(data)

    def json(self):
        return self.data


def groq(details=None, reply="Sure."):
    content = json.dumps({"reply": reply, "details": details or {}, "confirmed": False, "interest": "high", "summary": "ERP enquiry"})
    return Response(200, {"choices": [{"message": {"content": content}}]})


def wav(level, seconds=1.0):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(int(level).to_bytes(2, "little", signed=True) * int(16000 * seconds))
    return out.getvalue()


@mock.patch.dict(os.environ, {"GROQ_API_KEY": "test", "N8N_WEBHOOK_URL": "http://n8n.test/webhook/x"})
class Tests(unittest.TestCase):
    def test_mobile(self):
        self.assertEqual(normalize_mobile("+91 98765-43210"), "9876543210")
        self.assertEqual(normalize_mobile("९८७६५४३२१०"), "9876543210")
        for bad in ("12345", "1234567890", "98765abc43210"):
            self.assertEqual(normalize_mobile(bad), "")

    def test_classify(self):
        self.assertEqual(classify(FULL, "high"), "Hot")
        self.assertEqual(classify({"project_requirements": "website"}, "low"), "Cold")

    def test_silence_rejected(self):
        for bad in (b"", wav(0), wav(5000, 0.1)):
            with self.assertRaises(SpeechError):
                check_audio(bad)
        check_audio(wav(5000))

    def test_confirmation_and_memory(self):
        convo = Conversation()
        with mock.patch("requests.post", return_value=groq(FULL)):
            reply, submit = sales_agent.respond(convo, "my details", "en")
        self.assertFalse(submit)
        self.assertIn("9 8 7 6", reply)
        with mock.patch("requests.post", return_value=groq()) as post:
            _, submit = sales_agent.respond(convo, "what services do you have", "en")
            self.assertFalse(submit)
            _, submit = sales_agent.respond(convo, "yes", "en")
            self.assertTrue(submit)
        self.assertIn("my details", json.dumps(post.call_args.kwargs["json"]["messages"]))

    def test_no_is_not_yes(self):
        convo = Conversation(lead=dict(FULL), awaiting_confirmation=True)
        with mock.patch("requests.post", return_value=groq()):
            self.assertFalse(sales_agent.respond(convo, "yes but wait, do not submit", "en")[1])

    def test_webhook_success_then_duplicate_blocked(self):
        convo = Conversation(lead=dict(FULL))
        with mock.patch("requests.post", return_value=Response(200, {"success": True})) as post:
            payload = submit_lead(convo)
            with self.assertRaises(WebhookError):
                submit_lead(convo)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(len(payload), 11)

    def test_webhook_failures(self):
        for effect in (requests.Timeout(), requests.ConnectionError()):
            with mock.patch("requests.post", side_effect=effect), self.assertRaises(WebhookError):
                submit_lead(Conversation(lead=dict(FULL)))
        for bad in (Response(500, {"success": False}), Response(200, {"message": "Workflow was started"})):
            convo = Conversation(lead=dict(FULL))
            with mock.patch("requests.post", return_value=bad), self.assertRaises(WebhookError):
                submit_lead(convo)
            self.assertFalse(convo.already_submitted())

    def test_missing_webhook_is_pending(self):
        with mock.patch.dict(os.environ, {"N8N_WEBHOOK_URL": ""}), self.assertRaisesRegex(WebhookError, "NOT saved"):
            submit_lead(Conversation(lead=dict(FULL)))

    def test_bad_key(self):
        with mock.patch("requests.post", return_value=Response(401, {})), self.assertRaises(sales_agent.AgentError):
            sales_agent.respond(Conversation(), "hi", "en")

    def test_ui_full_flow(self):
        def fake(url, **kwargs):
            return Response(200, {"success": True}) if "n8n" in url else groq(FULL)

        with mock.patch("requests.post", side_effect=fake), mock.patch("voice.text_to_speech.synthesize", return_value=None):
            app = AppTest.from_file("../app.py", default_timeout=30).run()
            app.chat_input[0].set_value("here are my details").run()
            app.chat_input[0].set_value("yes").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Enquiry saved" in s.value for s in app.success))


if __name__ == "__main__":
    unittest.main()
