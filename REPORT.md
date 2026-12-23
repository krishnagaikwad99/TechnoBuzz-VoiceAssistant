# Project Report: Technobuzz AI Voice Sales Agent

## 1. Objective
Act as a virtual sales executive: talk with a customer by voice, understand the need, collect details and create a lead automatically.

## 2. Architecture
| Module | Responsibility |
|---|---|
| `app.py` | Streamlit interface and session state |
| `voice/` | Speech-to-text (Groq Whisper) and text-to-speech (Edge TTS) |
| `agent/` | Prompt, memory, detail extraction, confirmation logic |
| `utils/validators.py` | Mobile validation and lead classification |
| `integrations/n8n_client.py` | Lead payload and webhook call |
| `workflows/` | n8n workflow and sheet headers |
| `knowledge/` | Company facts the agent may use |

## 3. Workflow
1. The customer records a message; silent or very short audio is rejected.
2. Whisper converts it to text.
3. The LLM returns JSON: spoken reply, details, confirmation, interest and summary.
4. Python validates the details. The application, not the model, decides when to read back and submit.
5. A confirmed lead is posted to n8n, checked again and written to Google Sheets.
6. Success is shown only if n8n replies `success: true`.

## 4. Key decisions
- Confirmation is enforced in code so the model cannot submit by itself.
- n8n owns the Google connection; Python holds no Google credentials.
- A fixed Lead ID per conversation prevents duplicate rows on retry.

## 5. Classification rules
| Signal | Points |
|---|---|
| Requirements described in detail / briefly | 2 / 1 |
| Budget stated as a figure | 2 |
| Timeline within 90 days / later | 2 / 1 |
| Interest high / medium / low | 2 / 1 / 0 |

Hot: 7 or more. Warm: 4 to 6. Cold: under 4.

## 6. Testing status
See `TESTING.md`.

## 7. Future improvements
Real-time streaming voice with interruption, duplicate check by mobile number, webhook authentication, email alerts, follow-up scheduling and a database.
