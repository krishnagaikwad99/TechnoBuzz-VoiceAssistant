# Technobuzz AI Voice Sales Agent

A turn-based voice sales assistant for Technobuzz Systems that answers service questions, collects enquiry details and saves confirmed leads to Google Sheets through n8n.

## Features
- Hands-free two-way call: press Start call once, then talk and listen in turns; Interrupt button, or interrupt by voice with headphones
- Voice recording, Groq Whisper speech-to-text, Edge TTS replies, typed input as backup
- Context-aware answers from an editable knowledge file; conversation memory
- Collects 7 details, validates Indian mobile numbers, reads them back before submitting
- Manual correction panel, Hot/Warm/Cold estimate, conversation summary
- English, Hindi and Marathi
- Clear errors; success is shown only when n8n confirms the save

## Technology
Python 3.11+, Streamlit, Groq API (LLM and Whisper), Edge TTS, requests, python-dotenv, n8n, Google Sheets.

## Architecture

    Microphone -> Streamlit -> Groq Whisper -> Groq LLM -> Edge TTS -> Speaker
                      |
                      | confirmed lead (JSON, HTTP POST)
                      v
    n8n: Receive Lead -> Organize Fields -> Is Lead Valid -> Google Sheets -> Reply

## Install and run (Windows, Command Prompt)
Open a Command Prompt inside this folder (the one with `app.py`).

    python --version
(3.11 or newer. If missing: `winget install -e --id Python.Python.3.12`, then reopen Command Prompt.)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    notepad .env
    streamlit run app.py --server.address localhost

macOS/Linux: use `python3`, `source .venv/bin/activate` and `cp`.

Next time only: `.venv\Scripts\activate` then the `streamlit run` line.

## API configuration (.env)
- `GROQ_API_KEY`: create at https://console.groq.com/keys
- `N8N_WEBHOOK_URL`: the Production URL from the n8n step below

Restart the app after editing `.env`. Never share or upload this file.

## Google Sheets
1. Create a sheet named `Technobuzz_AI_Leads`. Keep the first tab named `Sheet1`.
2. Put these headers in row 1 (File > Import > `workflows/sheet_headers.csv` > Replace current sheet, then check the tab is still `Sheet1`):

   Lead ID, Customer Name, Mobile Number, Company Name, Required Service, Project Requirements, Estimated Budget, Expected Timeline, Lead Classification, Conversation Summary, Created At

## n8n workflow (n8n Cloud)
1. Start a free trial at https://n8n.io (14 days).
2. Create a workflow, open the top-right menu, choose Import from file, pick `workflows/technobuzz_lead_workflow.json`.
3. Open **Save to Google Sheet**. Create a Google Sheets credential with Sign in with Google.
4. Under Document select `Technobuzz_AI_Leads`; Sheet is `Sheet1`. Mapping: Map Automatically. Column to match on: `Lead ID`.
5. Save, then **Publish** (activate).
6. Open **Receive Lead**, copy the **Production URL** into `.env`.

The node appends a new row per lead; if the same Lead ID is sent again it updates that row instead of adding another.

## Testing
Offline tests (no keys needed):

    python -m unittest -v

Live test:
1. Say: "I need an ERP system for my company." Ask about another service.
2. Give a name, a wrong mobile number, then a correct one.
3. Give requirements, budget and timeline. Say "yes" when read back.
4. Check the new row in the sheet and the run in n8n Executions.

## Deployment (Streamlit Community Cloud)
1. Push this folder to a GitHub repository (`.env` is ignored).
2. At https://share.streamlit.io create an app with main file `app.py`.
3. In the app's Secrets add `GROQ_API_KEY = "..."` and `N8N_WEBHOOK_URL = "..."`.

A public link lets anyone use your Groq quota and add leads, so share it carefully.

## Known limitations
- The call takes turns (it is not full-duplex): a pause of about 1.3 seconds ends your turn, and noisy rooms can delay it. Interrupting by voice needs headphones.
- Browser autoplay rules may require pressing play.
- Edge TTS is an unofficial free service and can change or fail; text still works.
- Free Groq limits apply.
- Duplicate protection is per conversation, not across customers' separate visits.
- The webhook has no password; keep its URL private.
- Refreshing the page clears the conversation.
- Lead classification is an automatic estimate, not a company sales decision.
- Customer audio and text are sent to Groq, and reply text to Microsoft's speech service; use test data for demos.
