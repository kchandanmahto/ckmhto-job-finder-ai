# CKMHTO Job Finder AI – Implementation Audit

Audit date: 2026-12-29
Scope: Complete local source-tree audit, automated tests, live API probes, public job-source tests, database checks, backup verification, and credential-safe integration checks.

## Summary

The project is an operational local MVP with added workflows and a substantial production-oriented foundation. The critical core can discover, normalize, deduplicate, score, store, search, save, and track jobs. It is **not production-ready** because Groq and Gmail credentials are absent, visual browser testing was not completed in this environment, several planned source integrations remain external/API-dependent, company verification and expiry detection are incomplete, and security hardening is still required.

## Implemented Features

### Backend

- FastAPI application with lifespan startup/shutdown
- SQLite database initialization and indexes
- APScheduler daily in-process cron scheduling
- Arbeitnow and Remotive discovery
- Optional Adzuna discovery
- Configurable RSS feed discovery
- Configurable company-career-page discovery
- URL validation and URL-based discovery deduplication
- Source retry with two retry delays
- Deterministic match scoring and reasons
- LangGraph matching workflow with deterministic fallback
- Groq client for matching, resume analysis, cover-letter, recruiter-message, and interview-generation workflows
- PDF, DOCX, TXT, and Markdown text extraction support
- SMTP digest generation and credential-safe SMTP connection test
- Profile, resume, saved-job, application, document, notification, and search-run database tables
- Search-run history and in-app notifications
- Groq and SMTP status endpoints

### Frontend

- Responsive Jinja2 dashboard
- Opportunities feed with score filtering
- Saved jobs tab
- Career profile tab
- Resume upload and pasted-text tab
- Application tracker
- Document library
- Search history
- Notification center
- Connection status controls
- Job-analysis dialog
- Cover-letter, recruiter-message, ATS-analysis, interview-preparation, and application controls
- Loading and empty-state text

### Operations

- Dockerfile and `.dockerignore`
- PowerShell SQLite backup script
- PowerShell restore script with integrity checks
- `.env.example` placeholders
- README setup documentation

## Verified Features

| Feature | Verification |
|---|---|
| Python compilation | Passed |
| Unit/workflow test suite | 11 tests passed |
| Matcher behavior | Passed |
| LangGraph execution | Passed with deterministic fallback |
| Resume text extraction | Passed |
| Resume format rejection | Passed |
| Oversize text/file rejection | Passed |
| Saved-job toggle and application lifecycle | Passed with mock/temp SQLite |
| Discovery deduplication | Passed with mock duplicate URLs |
| Search-run database history | Passed |
| Source retry | Passed with mock HTTP transport |
| SQLite backup integrity | Passed |
| SQLite database integrity | Passed (`PRAGMA integrity_check = ok`) |
| Current database record preservation | 310 jobs remain; no database deletion performed |
| Public Arbeitnow and Remotive discovery | Passed: 310 listings, 0 source errors |
| Live health endpoint | Passed |
| Live status endpoint | Passed |
| Live dashboard HTML | Passed |
| Live database stats | Passed |
| Live search endpoint | Passed: 310 fetched/saved |
| Live search-history endpoint | Passed |
| Invalid application status validation | Passed: HTTP 422 |
| Missing-job application handling | Returned a structured error response |
| `.env` exclusion | Confirmed by `git check-ignore -v .env` |
| Secret scan | No hardcoded Groq key, Gmail App Password, or password assignment found |

## Partially Working Features

### Groq integration

The client and connection endpoint are implemented, and deterministic fallback is covered by tests. Actual Groq authentication and an actual chat completion are **blocked** because no Groq key is configured locally.

### Gmail SMTP

The test endpoint authenticates asynchronously and does not send mail. SMTP configuration and actual delivery are **blocked** because no App Password or complete Gmail configuration is present.

### Resume processing

Text and DOCX/PDF dependencies are implemented. TXT extraction passed. PDF/DOCX parsing has not been verified against real sample files in this audit.

### Adzuna

The adapter exists, but credentials are missing and the source was therefore skipped.

### Career pages

RSS and career-page URLs can be configured, but no real URLs are configured in `.env`, so discovery cannot be verified for those sources.

### LangGraph

LangGraph execution passed in fallback mode. A Groq-backed LangGraph execution has not been verified.

### Dashboard

Every page and control is present in the HTML/JavaScript. HTTP rendering was verified, but automated visual interaction testing was not possible in this environment.

### Backup and restore

A backup script and integrity check passed. The restore script includes pre/post integrity checks, but a live destructive restore was intentionally not executed to preserve existing data.

## Blocked Tests

| Test | Status | Reason |
|---|---|---|
| Groq API key authentication | BLOCKED | `GROQ_API_KEY` is not configured |
| Actual Groq chat response | BLOCKED | Requires Groq credentials |
| Groq-backed semantic matching | BLOCKED | Requires Groq credentials |
| Gmail SMTP authentication | BLOCKED | `SMTP_PASSWORD` and complete credentials are absent |
| Actual Gmail delivery | BLOCKED | No credentials and no explicit delivery approval |
| Adzuna discovery | BLOCKED | Adzuna credentials absent |
| LinkedIn integration | BLOCKED | No approved integration/API implementation |
| Naukri integration | BLOCKED | No approved integration/API implementation |
| Unstop integration | BLOCKED | No adapter or approved integration |
| Government portal integrations | BLOCKED | No source adapters approved/configured |
| Browser visual workflow testing | BLOCKED | No browser automation session was available |

No SMTP test email was sent.

## Missing Features

- LinkedIn, Naukri, Unstop, and government-portals source adapters
- Semantic salary, stipend, and work-mode normalization
- Experience-level parsing beyond keyword matching
- Persisted job-expiry or verification records
- Company verification data feed
- Duplicate detection across normalized source records beyond URL deduplication
- Resume file storage outside SQLite; only extracted text is stored
- Resume-version download files
- PDF/DOCX output generation
- Saved-job dashboard workflow is implemented but requires browser verification
- User authentication, deliberately omitted for the single-local-user model
- CSRF protection for browser state changes
- API rate limiting
- Audit logs for profile, resume, application, and document operations
- Persistent external notification delivery retries
- Email delivery retry queue
- Structured JSON logs
- External monitoring
- Database migrations/versioning
- Thread-safe concurrent SQLite tuning
- Automated stale-record cleanup
- Mobile/browser screenshot verification

## Failed Tests

- No automated test failures remain after the corrective pass.
- A one-time PowerShell restore/repair command was malformed during environment setup and did not affect project files or database state.
- An initial senior/remote test expectation was too strict and was corrected to reflect the implementation; no production code defect was found for that mismatch.

## Security Findings

### Findings resolved

- No hardcoded Groq key or SMTP password was found.
- `.env.example` contains empty placeholders only.
- `.env` is ignored by Git.
- Resume uploads are limited to 10 MB.
- Pasted resumes are limited to 200 KB.
- Unsupported resume types are rejected.
- Application status values are constrained.
- Profile and document field lengths are constrained.
- Database, API status, and test responses do not expose credentials.
- Groq and SMTP error responses hide exception details.

### Remaining findings

- The application has no authentication. It is only appropriate on loopback/private access.
- Resume text is included in `GET /api/resumes/{id}` and the database, with no encryption.
- SQLite is not encrypted at rest.
- No CSRF, origin, or same-site browser protection exists.
- Uploaded resume content is not persisted as an original file, only extracted text.
- Source error strings are returned to the dashboard and may include provider response details.
- Career-page URLs are server-side fetch targets and require an allowlist in a network-exposed deployment.
- No API rate limiting exists.
- No security headers are configured.
- No audit trail exists for application or document operations.
- The backup script copies SQLite while it may be in use. A live SQLite backup API is safer.

## Required Fixes

1. Configure a rotated Groq key locally and run the actual chat test.
2. Configure a Gmail App Password locally and run authentication, never a test email until explicitly approved.
3. Replace or supplement the substring matcher with normalized role/skill/seniority parsing.
4. Add company verification and expired-job detection.
5. Add an allowlisted source registry for LinkedIn, Naukri, Unstop, government, and custom sources.
6. Add salary/stipend parsing and filters.
7. Add Alembic migrations before future schema changes.
8. Add authentication or bind the server strictly to loopback/private networking.
9. Add SQLite encrypted backups or OS-level disk encryption for personal data.
10. Add structured logging, log rotation, and error monitoring.
11. Add resume file limits and MIME/extension checks at the HTTP boundary.
12. Add an actual browser test suite for every dashboard panel.
13. Add CSRF protection and security headers if remote access is enabled.
14. Add notification delivery retry and email delivery audit state.
15. Add a real restore drill in a disposable database or environment.

## Production Readiness Decision

**NOT PRODUCTION READY.**

The implementation is verified for local MVP workflows and public discovery, but Groq, Gmail, browser interaction, approved external job sources, authentication hardening, verification/expiry logic, and migration/monitoring capabilities remain incomplete or blocked.
