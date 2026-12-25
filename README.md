# Generic Autonomous AI Conversation Studio

A local Streamlit application for creating and observing autonomous conversations between two independently configured AI agents.

## Requirements

- Python 3.11 or newer
- A Google Gemini API key
- Optional local TTS support from `pyttsx3`

## Setup

```powershell
cd D:\agents-talking
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GOOGLE_API_KEY` in `.env`. Configure optional `DAILY_BUDGET_USD`, `SESSION_BUDGET_USD`, `MAX_OUTPUT_TOKENS`, and `MAX_CONTEXT_MESSAGES`.

## Run

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit.

## Default Model IDs

- Agent A default: `gemini-3.1-flash-lite`
- Agent B default: `gemini-3.8-flash`

The model IDs are registry entries and are not silently replaced. Verify provider access and pricing before production use.

## Tests

```powershell
pytest -q
```

## Notes

- API credentials remain in environment variables and are never displayed in the frontend.
- SQLite history is stored in `data/conversations.db`.
- The conversation loop has no fixed topic sequence or response scripts.
- START, PAUSE, RESUME, STOP, and NEW CONVERSATION control the local session.
- Stop can cancel a pending generation task where the SDK and event loop permit it.
