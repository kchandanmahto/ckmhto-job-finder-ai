<!-- # CKMHTO Job Finder AI

Personal job-search MVP: collect public listings, score them against your preferences, save to SQLite, and send a daily email digest.

## Stack
Python 3.11/3.12, FastAPI, SQLite, APScheduler, HTTPX, LangGraph, Groq, and Gmail API OAuth 2.0. Existing SMTP support remains a legacy fallback.

## Windows setup
```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
```
Edit `.env` and configure the Groq and Gmail values described below. Never commit `.env`, `credentials.json`, or `token.json`.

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
Transparent rule-based score is used as a fallback. When configured, Groq provides semantic matching and career-document generation through LangGraph workflows.

## Endpoints
`GET /health`, `GET /api/stats`, `GET /api/jobs`, `POST /api/search`, `POST /api/email-digest`, and the integration routes under `/api/integrations`.

## Safety
No automatic applications. No login/CAPTCHA bypass or restricted scraping. Keep secrets in `.env`.

## Groq setup
1. Open [Groq Console API Keys](https://console.groq.com/keys) and create a key.
2. Add `GROQ_API_KEY=<your-key>` to the local `.env` file. Do not paste the key into chat or source files.
3. Set `GROQ_MODEL` to a supported model. The default `llama-3.3-70b-versatile` is listed in the [Groq supported models](https://console.groq.com/docs/models).
4. Start the app and use **Test Groq Connection** in the dashboard. This performs a real, small chat completion.

If a key was shared in chat, logs, screenshots, or source control, revoke it and create a replacement.

## Gmail API OAuth setup
1. Open [Google Cloud Console](https://console.cloud.google.com/), create/select a project, and enable **Gmail API**.
2. Configure Google Auth Platform consent-screen branding and audience. For an external testing app, add the account you will authorize as a test user.
3. In Data Access, add only `https://www.googleapis.com/auth/gmail.send`. Do not add inbox-read scopes.
4. Create an OAuth Client ID of type **Web application**.
5. Add this authorized redirect URI (must match `.env`):
   `http://127.0.0.1:8000/api/integrations/gmail/callback`
6. Download the OAuth client JSON and place it at the project root as `credentials.json`. The file is ignored by Git.
7. Set the following in your local `.env`:
   ```dotenv
   GOOGLE_CLIENT_SECRETS_FILE=credentials.json
   GOOGLE_TOKEN_FILE=token.json
   GMAIL_SENDER_EMAIL=your_gmail_address@gmail.com
   GMAIL_RECIPIENT_EMAIL=your_gmail_address@gmail.com
   GMAIL_REDIRECT_URI=http://127.0.0.1:8000/api/integrations/gmail/callback
   ```
8. Start the app on `127.0.0.1:8000`, click **Connect Gmail**, and complete Google's consent screen in the browser. The send-only OAuth token is stored locally in the ignored `token.json`.
9. Click **Test Gmail Connection** to validate the local OAuth token and create the Gmail API client. This does not send email or read the inbox.
10. Only when you intentionally want a real message, click **Send One Test Email** and confirm the prompt. The app sends one message to `GMAIL_RECIPIENT_EMAIL` and reports the Gmail message ID.

If authorization expires or is revoked, remove the local `token.json`, restart the app, and click **Connect Gmail** again. Revoke the app at [Google Account third-party connections](https://myaccount.google.com/permissions).

The previous SMTP configuration and sending code remain available as a legacy fallback if Gmail OAuth is not configured.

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
``` -->



# CKMHTO Job Finder AI

**AI-Powered Job Discovery and Matching System**

CKMHTO Job Finder AI is a personal job-search application that collects public job listings, evaluates opportunities against career preferences, stores results in SQLite, and delivers daily job digests through Gmail.

The application combines rule-based matching with optional LLM-powered analysis using Groq and LangGraph.

## Core Features

- **Job Aggregation:** Collects listings from public job feeds.
- **Job Matching:** Evaluates opportunities against candidate preferences.
- **AI Integration:** Supports optional semantic matching and career-document generation.
- **Resume Processing:** Supports PDF, DOCX, TXT, and Markdown formats.
- **Data Storage:** Stores job listings in SQLite.
- **Scheduled Search:** Automates daily job searches using APScheduler.
- **Email Notifications:** Sends job digests through Gmail API OAuth 2.0.
- **REST API:** Provides endpoints for job search, retrieval, statistics, and integrations.
- **Docker Support:** Supports containerised execution.

## System Architecture

```text
           PUBLIC JOB SOURCES
             /           \
        Arbeitnow       Remotive
             \           /
              Job Collection
                    |
                    v
              Job Processing
                    |
                    v
                Match Engine
               /           \
          Rule-Based      Groq LLM
               \           /
                Match Score
                    |
                    v
              SQLite Database
                    |
             +------+------+
             |             |
             v             v
           FastAPI     Scheduler
             |             |
             v             v
          Job API      Email Digest
                           |
                           v
                       Gmail API
```

## Installation

### Requirements

- Windows 10/11
- Python 3.11 or 3.12
- Git
- Docker Desktop (optional)

### 1. Clone the Repository

```powershell
git clone https://github.com/kchandanmahto/ckmhto-job-finder-ai.git
cd ckmhto-job-finder-ai
```

### 2. Create a Virtual Environment

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
```

### 3. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

```powershell
copy .env.example .env
```

Configure the required credentials in `.env`.

### 5. Run the Application

```powershell
uvicorn app.main:app --reload
```

**Application:** http://127.0.0.1:8000

**API Documentation:** http://127.0.0.1:8000/docs

## Environment Configuration

### Groq Integration

Create an API key from [Groq Console](https://console.groq.com/keys).

Add the following configuration to `.env`:

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

Use **Test Groq Connection** in the dashboard to verify the integration.

### Gmail API Integration

The application uses Gmail API OAuth 2.0 with send-only permissions.

**Setup:**

1. Create a project in [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the Gmail API.
3. Configure the OAuth consent screen.
4. Add your account as a test user, if required.
5. Create an OAuth Client ID with the **Web application** type.
6. Add the following authorised redirect URI:

```text
http://127.0.0.1:8000/api/integrations/gmail/callback
```

7. Download the OAuth credentials and save them as `credentials.json` in the project root.

Configure `.env`:

```dotenv
GOOGLE_CLIENT_SECRETS_FILE=credentials.json
GOOGLE_TOKEN_FILE=token.json

GMAIL_SENDER_EMAIL=your_email@gmail.com
GMAIL_RECIPIENT_EMAIL=your_email@gmail.com

GMAIL_REDIRECT_URI=http://127.0.0.1:8000/api/integrations/gmail/callback
```

**Authorisation:**

1. Start the application.
2. Select **Connect Gmail**.
3. Complete Google's OAuth consent process.
4. Select **Test Gmail Connection**.
5. Select **Send One Test Email** only when you intend to send a real test message and confirm the prompt.

Required OAuth scope:

```text
https://www.googleapis.com/auth/gmail.send
```

The application does not request inbox-reading permissions.

SMTP is retained as a legacy fallback when Gmail OAuth is not configured.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/stats` | Job statistics |
| GET | `/api/jobs` | Retrieve stored jobs |
| POST | `/api/search` | Trigger job search |
| POST | `/api/email-digest` | Trigger email digest |
| Various | `/api/integrations/*` | Integration endpoints |

## Job Sources

| Source | Integration |
|---|---|
| Arbeitnow | Public job feed |
| Remotive | Public job feed |
| Adzuna India | Optional API integration |

Additional career-page and RSS feed URLs can be configured through `.env`:

```dotenv
CAREER_PAGE_URLS=
RSS_FEED_URLS=
```

Multiple URLs can be provided as comma-separated values.

Verify job listings on the employer's official career page before applying.

## Automated Scheduling

The default daily search schedule is **08:00 AM (Asia/Kolkata)**.

Configure the schedule in `.env`:

```dotenv
DAILY_SEARCH_HOUR=8
DAILY_SEARCH_MINUTE=0
```

The application must remain running for the in-process scheduler to execute.

## Database Backup

Run the PowerShell backup script:

```powershell
.\backup_data.ps1
```

Backups are saved in:

```text
backups/jobs-<timestamp>.db
```

## Docker

Build the image:

```powershell
docker build -t ckmhto-job-finder .
```

Run the container:

```powershell
docker run --rm -p 8000:8000 --env-file .env -v "${PWD}/data:/app/data" ckmhto-job-finder
```

**Application:** http://127.0.0.1:8000

## Security

- Keep API keys and OAuth credentials private.
- Never commit `.env`, `credentials.json`, or `token.json`.
- Use environment variables for sensitive configuration.
- Gmail integration uses send-only OAuth permissions.
- The application does not perform automatic job applications.
- No login or CAPTCHA bypass is implemented.

---

**CKMHTO.AI**

*Built with Python, FastAPI, LangGraph, Groq, and SQLite.*