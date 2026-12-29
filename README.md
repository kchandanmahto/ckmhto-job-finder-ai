# CKMHTO Job Finder AI

Personal job-search MVP: collect public listings, score them against your preferences, save to SQLite, and send a daily email digest.

## Stack
Python 3.11/3.12, FastAPI, SQLite, APScheduler, HTTPX, SMTP email.

## Windows setup
```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
```
Edit `.env` and set `EMAIL_TO`, `EMAIL_FROM`, `SMTP_USERNAME`, and `SMTP_PASSWORD`. For Gmail, use a Google App Password (not your normal password). Never commit `.env`.

Run:
```powershell
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Daily schedule
Daily search runs at 08:00 Asia/Kolkata by default. Change `DAILY_SEARCH_HOUR` and `DAILY_SEARCH_MINUTE` in `.env`.
The app must remain running for its in-process scheduler to execute. For dependable daily runs, deploy to an always-on host or use a cloud scheduler. Free hosts may sleep.

## Sources
Arbeitnow and Remotive public job feeds. Optional Adzuna India integration requires API credentials. API coverage and terms can change. Listings may be stale or unsuitable; verify every opportunity on the employer's original page.

## Matching
Transparent rule-based score: role relevance (35), skill overlap (35), location/remote (20), entry-level signals (10), seniority penalty (-25). This MVP does not claim to use an LLM yet.

## Endpoints
`GET /health`, `GET /api/stats`, `GET /api/jobs`, `POST /api/search`, `POST /api/email-digest`.

## Safety
No automatic applications. No login/CAPTCHA bypass or restricted scraping. Keep secrets in `.env`.

## Groq setup
1. Create a Groq API key in the Groq console.
2. Add `GROQ_API_KEY=<your-new-key>` to the local `.env` file.
3. Set `GROQ_MODEL` to a model currently available to the account, or leave it at the default.
4. Use **AI: test** in the dashboard to verify the connection without sending candidate data.

If a key was shared in chat, logs, screenshots, or source control, revoke it and create a replacement.

## Gmail setup
1. Enable two-factor authentication on the Gmail account.
2. Create a Google App Password for Mail.
3. Set `SMTP_USERNAME` and `EMAIL_FROM` to the Gmail address.
4. Set `SMTP_PASSWORD` to the App Password in `.env`.
5. Use **Email: test** to authenticate. It does not send an email.

## Resume formats
PDF, DOCX, TXT, and Markdown resumes are supported. Uploaded resume text is extracted locally before any optional Groq analysis.

## Optional source configuration
Set comma-separated URLs in:
- `CAREER_PAGE_URLS`
- `RSS_FEED_URLS`

## Local backup
Run:
```powershell
.\backup_data.ps1
```

Backups are written to `backups/jobs-<timestamp>.db`.

## Docker
```powershell
docker build -t ckmhto-job-finder .
docker run --rm -p 8000:8000 --env-file .env -v "${PWD}/data:/app/data" ckmhto-job-finder
```
