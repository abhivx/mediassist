# MediAssist: AI-Powered Healthcare Patient Assistant

A hospital website where patients register, browse doctors, and book, check, reschedule or cancel
appointments, either through normal pages or by chatting with an AI assistant. An admin manages
doctors, schedules and monitoring. **Demonstration project: synthetic data only, no medical advice.**

## Architecture

```
Browser (HTML/CSS/JS)  --->  Flask API (Python)  --->  SQLite
        |                        ^   |
        | chat message           |   | 15-minute agent token + API key
        v                        |   v
   POST /api/chat  ----->  Make.com webhook  --->  AI Agent --(HTTP tools)--> Flask API
                                                      
Make "daily reminders" scenario --(API key)--> /api/reminders/due --> Gmail --> /api/reminders/sent
```

- The website and the AI agent use the **same API and the same rules**. The agent has no special database access.
- The agent never sees the patient's password. It gets a **short-lived token** valid for one patient.

## Features
- Patients: register and log in, browse doctors by department, book, reschedule and cancel, appointment history, AI chat with saved history.
- AI assistant: availability, next free slot, booking, rescheduling, cancelling. It asks for confirmation before any change and gives administrative help only (no diagnoses, no prescriptions; emergencies are sent to 112).
- Admin: manage doctors and weekly schedules, view and cancel appointments, summary figures, audit log (filter by web or agent).
- Reminders: a daily Make scenario emails patients the day before their appointment, exactly once, without the reason for the visit.

## Security design
- Passwords hashed (Werkzeug). Login returns a signed JWT; the role is re-read from the database on every request.
- Parameterized SQL everywhere. All text shown on pages is escaped (XSS).
- Agent calls need **two locks**: a valid agent token and the `X-API-Key`. Agent tokens cannot call chat or chat-history routes and only work for patient accounts.
- Other patients' records answer 404, as if they did not exist.
- Double booking is blocked in the database (unique index) and returns 409 with the free slots.
- Audit log records actions with the source (`web` or `agent`).
- Webhook to Make is protected by its own key. Secrets live in `backend/.env` (never committed).
- Flask debug mode is off by default.

## Tech stack
Python 3, Flask, SQLite, PyJWT, HTML/CSS/JavaScript (no framework), Make.com (AI Agent, webhooks, Gmail), ngrok (public tunnel for Make), pytest.

## Setup
```powershell
git clone https://github.com/abhivx/mediassist.git
cd mediassist
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd backend
copy .env.example .env      # then fill in the values (see below)
python seed.py              # creates the database with demo doctors and patients
python reset_demo_passwords.py   # choose your own demo passwords
python app.py
```
Open http://localhost:5000 (always use port 5000).

`.env` values: `SECRET_KEY` (long random text), `MAKE_API_KEY` (shared secret that the Make tools send as `X-API-Key`), `MAKE_WEBHOOK_URL` and `MAKE_WEBHOOK_KEY` (from the Make webhook), `PUBLIC_API_URL` (public address of the tunnel).

## Running the AI part
1. `python app.py` (Flask), 2. `ngrok http 5000` (tunnel with a fixed domain), 3. switch the Make chat scenario ON.
Switch it OFF when finished, because every chat message uses Make credits.

## Tests
```powershell
cd backend
python -m pytest -q
```
35 automated tests (security, roles, privacy, booking, double booking, reminders) run on a temporary database, never on real data.
The AI agent is checked with the written list in `docs/safety-checklist.md`.

## Known limits
- Demo only: synthetic data, no real patient information, not a medical device.
- The AI can make mistakes; confirmations and server-side rules limit the damage, and the server stays the final authority.
- Free-plan limits: Make credits, one ngrok domain. The laptop must be on for chat and reminders to work.
- No rate limiting on login yet. SQLite suits a demo, not a hospital.

## Ideas for later
Schedule editor in the admin pages, one booking per doctor per day, SMS reminders, login rate limiting, a hosted server so reminders run unattended.