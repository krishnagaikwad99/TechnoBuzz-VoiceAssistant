# Acceptance checklist

PASSED = tested during development. PENDING = needs your own keys, accounts or hardware.

| # | Test | Status | How it was tested |
|---|---|---|---|
| 1 | Streamlit app launches | PASSED | Desktop and mobile-size browser |
| 2 | Microphone recording | PENDING | Passed only with a simulated microphone |
| 3 | Speech-to-Text | PENDING | Needs a Groq key |
| 4 | Contextual AI responses | PENDING | Needs a Groq key |
| 5 | Playable Text-to-Speech | PENDING | Speech service was unreachable from the test machine |
| 6 | Conversation memory | PASSED | Simulated AI: history is sent on later turns |
| 7 | Detail collection | PENDING | Logic passed with simulated AI; check with real AI |
| 8 | Mobile validation | PASSED | Unit tests |
| 9 | Confirmation before submission | PASSED | Unit and interface tests |
| 10 | Python to n8n | PASSED | Real local n8n |
| 11 | n8n processes a lead | PASSED (partly) | Real local n8n with the Google Sheets node replaced by a stand-in |
| 12 | Google Sheets receives the lead | PENDING | Needs your Google account |
| 13 | Error handling | PASSED | Simulated timeouts, bad key, failed webhook, silent audio |

Not yet tested at all: Windows, n8n Cloud, Streamlit Cloud deployment, Hindi and Marathi with real services.
