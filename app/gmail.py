import asyncio
import base64
import html
import os
import secrets
import subprocess
import stat
import time
from email.message import EmailMessage
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.config import (
    GMAIL_REDIRECT_URI,
    GMAIL_RECIPIENT_EMAIL,
    GMAIL_SENDER_EMAIL,
    GOOGLE_CLIENT_SECRETS_FILE,
    GOOGLE_TOKEN_FILE,
)


GMAIL_SEND_SCOPE="https://www.googleapis.com/auth/gmail.send"
GMAIL_SCOPES=[GMAIL_SEND_SCOPE]
_oauth_states={}
_last_test_result={"status":"not_tested","message":"Gmail has not been tested in this session."}


class GmailUnavailable(RuntimeError):
    pass


class GmailReconnectRequired(GmailUnavailable):
    pass


def _project_path(value):
    path=Path(value).expanduser()
    project_root=Path(__file__).resolve().parent.parent
    return path if path.is_absolute() else project_root/path


def oauth_configuration():
    secrets_path=_project_path(GOOGLE_CLIENT_SECRETS_FILE)
    sender_configured=bool(GMAIL_SENDER_EMAIL and not GMAIL_SENDER_EMAIL.lower().startswith("your_"))
    recipient_configured=bool(GMAIL_RECIPIENT_EMAIL and not GMAIL_RECIPIENT_EMAIL.lower().startswith("your_"))
    return {
        "configured":secrets_path.is_file() and sender_configured and recipient_configured,
        "client_secrets_present":secrets_path.is_file(),
        "sender_email":GMAIL_SENDER_EMAIL if sender_configured else "",
        "recipient_configured":recipient_configured,
    }


def oauth_status():
    config=oauth_configuration()
    token_path=_project_path(GOOGLE_TOKEN_FILE)
    authorized=False
    reconnect_required=False
    if token_path.is_file():
        try:
            credentials=Credentials.from_authorized_user_file(str(token_path),GMAIL_SCOPES)
            has_send_scope=set(credentials.scopes or [])=={GMAIL_SEND_SCOPE}
            authorized=has_send_scope and bool(credentials.valid or credentials.refresh_token)
            reconnect_required=not authorized
        except Exception:
            reconnect_required=True
    return {
        "oauth_configured":config["configured"],
        "client_secrets_present":config["client_secrets_present"],
        "authorized":authorized,
        "reconnect_required":reconnect_required,
        "sender_email":config["sender_email"],
        "last_test_result":dict(_last_test_result),
    }


def _new_flow(state=None):
    config=oauth_configuration()
    if not config["client_secrets_present"]:
        raise GmailUnavailable("Google OAuth client credentials file is missing.")
    if not config["sender_email"] or not config["recipient_configured"]:
        raise GmailUnavailable("GMAIL_SENDER_EMAIL and GMAIL_RECIPIENT_EMAIL must be configured.")
    try:
        flow=Flow.from_client_secrets_file(
            str(_project_path(GOOGLE_CLIENT_SECRETS_FILE)),
            scopes=GMAIL_SCOPES,
            state=state,
        )
    except Exception as exc:
        raise GmailUnavailable(f"Google OAuth client file is invalid ({type(exc).__name__}).") from None
    flow.redirect_uri=GMAIL_REDIRECT_URI
    return flow


def create_authorization_url():
    flow=_new_flow()
    url,state=flow.authorization_url(
        access_type="offline",
        include_granted_scopes="false",
        prompt="consent",
    )
    now=time.monotonic()
    for old_state,(created_at,_) in list(_oauth_states.items()):
        if now-created_at>600:
            _oauth_states.pop(old_state,None)
    _oauth_states[state]=(now,flow)
    return url


def _write_token(credentials):
    token_path=_project_path(GOOGLE_TOKEN_FILE)
    token_path.parent.mkdir(parents=True,exist_ok=True)
    temporary_path=token_path.with_name(f"token_{secrets.token_hex(8)}.json")
    try:
        temporary_path.write_text(credentials.to_json(),encoding="utf-8")
        try:
            os.chmod(temporary_path,stat.S_IRUSR|stat.S_IWUSR)
        except OSError:
            pass
        _restrict_token_permissions(temporary_path)
        temporary_path.replace(token_path)
        try:
            os.chmod(token_path,stat.S_IRUSR|stat.S_IWUSR)
        except OSError:
            pass
        _restrict_token_permissions(token_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _restrict_token_permissions(path):
    if os.name!="nt":
        return
    identity=subprocess.run(["whoami"],capture_output=True,text=True,check=True).stdout.strip()
    subprocess.run(
        ["icacls",str(path),"/inheritance:r","/grant:r",f"{identity}:(F)"],
        capture_output=True,text=True,check=True,
    )


def complete_authorization(state,authorization_response):
    saved=_oauth_states.pop(state,None)
    if not saved or time.monotonic()-saved[0]>600:
        raise GmailUnavailable("OAuth state expired or was already used. Reconnect Gmail.")
    flow=saved[1]
    try:
        flow.fetch_token(authorization_response=authorization_response)
        credentials=flow.credentials
        granted=set(credentials.scopes or [])
        if granted!={GMAIL_SEND_SCOPE}:
            raise GmailUnavailable("Google authorization did not grant only the required Gmail send permission.")
        _write_token(credentials)
    except GmailUnavailable:
        raise
    except Exception as exc:
        raise GmailUnavailable(f"Google authorization failed ({type(exc).__name__}).") from None


def authenticate_gmail():
    token_path=_project_path(GOOGLE_TOKEN_FILE)
    if not token_path.is_file():
        raise GmailReconnectRequired("Gmail is not authorized. Connect Gmail from the dashboard.")
    try:
        credentials=Credentials.from_authorized_user_file(str(token_path),GMAIL_SCOPES)
        if credentials.expired:
            if not credentials.refresh_token:
                raise GmailReconnectRequired("Gmail authorization expired. Reconnect Gmail from the dashboard.")
            credentials.refresh(Request())
            _write_token(credentials)
        if not credentials.valid:
            raise GmailReconnectRequired("Gmail authorization is invalid. Reconnect Gmail from the dashboard.")
        if set(credentials.scopes or [])!={GMAIL_SEND_SCOPE}:
            raise GmailReconnectRequired("Gmail token lacks the send-only permission. Reconnect Gmail.")
        return credentials
    except GmailReconnectRequired:
        raise
    except RefreshError:
        raise GmailReconnectRequired("Gmail authorization was revoked or expired. Reconnect Gmail.") from None
    except Exception as exc:
        raise GmailUnavailable(f"Could not load Gmail authorization ({type(exc).__name__}).") from None


def get_gmail_service():
    credentials=authenticate_gmail()
    try:
        return build("gmail","v1",credentials=credentials,cache_discovery=False)
    except Exception as exc:
        raise GmailUnavailable(f"Gmail service initialization failed ({type(exc).__name__}).") from None


def _test_connection_sync():
    get_gmail_service()
    return {
        "connected":True,
        "sender_email":GMAIL_SENDER_EMAIL,
        "message":"Send-only OAuth token validated and Gmail API client initialized. No email was sent.",
    }


async def test_gmail_connection():
    global _last_test_result
    status=oauth_status()
    if not status["oauth_configured"]:
        result={"status":"not_configured","message":"OAuth client file or Gmail sender/recipient configuration is missing."}
        _last_test_result=result
        return {"connected":False,"reason":result["message"]}
    if not status["authorized"]:
        result={"status":"not_authorized","message":"Gmail is not authorized. Connect Gmail from the dashboard."}
        _last_test_result=result
        return {"connected":False,"reason":result["message"],"reconnect_required":status["reconnect_required"]}
    try:
        result=await asyncio.to_thread(_test_connection_sync)
        _last_test_result={"status":"connected","message":"Gmail API authentication succeeded."}
        return result
    except GmailUnavailable as exc:
        _last_test_result={"status":"disconnected","message":str(exc)}
        return {"connected":False,"reason":str(exc),"reconnect_required":isinstance(exc,GmailReconnectRequired)}
    except HttpError as exc:
        message="Gmail API request failed; check authorization and Gmail API access."
        if getattr(exc.resp,"status",None) in {401,403}:
            message="Gmail authorization is invalid or missing the send permission. Reconnect Gmail."
        _last_test_result={"status":"disconnected","message":message}
        return {"connected":False,"reason":message,"reconnect_required":getattr(exc.resp,"status",None)==401}
    except Exception as exc:
        message=f"Gmail connection failed ({type(exc).__name__})."
        _last_test_result={"status":"disconnected","message":message}
        return {"connected":False,"reason":message}


def _build_message(recipient,subject,plain_text,html):
    message=EmailMessage()
    message["To"]=recipient
    message["From"]=GMAIL_SENDER_EMAIL
    message["Subject"]=subject
    message.set_content(plain_text)
    message.add_alternative(html,"html")
    encoded=base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    return {"raw":encoded}


def _send_message_sync(recipient,subject,plain_text,html):
    payload=_build_message(recipient,subject,plain_text,html)
    service=get_gmail_service()
    try:
        response=service.users().messages().send(userId="me",body=payload).execute()
    except HttpError as exc:
        raise GmailUnavailable("Gmail API rejected the message. Verify authorization and sender settings.") from None
    message_id=response.get("id")
    if not message_id:
        raise GmailUnavailable("Gmail API returned no message ID.")
    return message_id


async def send_test_email():
    if not oauth_configuration()["configured"]:
        return {"sent":False,"reason":"Google OAuth and Gmail sender/recipient settings are required."}
    try:
        message_id=await asyncio.to_thread(
            _send_message_sync,
            GMAIL_RECIPIENT_EMAIL,
            "CKMHTO Job Finder AI – Gmail integration test",
            "This is the one test email requested from the CKMHTO Job Finder AI dashboard.",
            "<p>This is the one test email requested from the <strong>CKMHTO Job Finder AI</strong> dashboard.</p>",
        )
        return {"sent":True,"message_id":message_id}
    except GmailUnavailable as exc:
        return {"sent":False,"reason":str(exc),"reconnect_required":isinstance(exc,GmailReconnectRequired)}
    except HttpError as exc:
        return {"sent":False,"reason":"Gmail API send failed. Verify Gmail authorization and API access."}
    except Exception as exc:
        return {"sent":False,"reason":f"Gmail send failed ({type(exc).__name__})."}


async def send_job_alert(job):
    title=str(job.get("title","Job opportunity"))
    company=str(job.get("company",""))
    url=str(job.get("url",""))
    score=int(job.get("match_score",0))
    plain=f"{title} — {company}\nMatch: {score}/100\nApply: {url}"
    html_body=f"<h2>{html_escape(title)}</h2><p>{html_escape(company)} · Match {score}/100</p><p><a href=\"{html_escape(url,quote=True)}\">View original job</a></p>"
    return await asyncio.to_thread(_send_message_sync,GMAIL_RECIPIENT_EMAIL,f"Job alert: {title}",plain,html_body)


async def send_daily_digest(jobs):
    if not jobs:
        return {"sent":False,"reason":"No new matching jobs to email."}
    lines=["Your matching job opportunities:",""]
    html_parts=["<h2>Your matching job opportunities</h2>"]
    for job in jobs:
        title=str(job.get("title","Untitled"))
        company=str(job.get("company",""))
        location=str(job.get("location",""))
        score=int(job.get("match_score",0))
        url=str(job.get("url",""))
        reasons=str(job.get("match_reasons",""))
        lines.extend([f"{title} — {company}",f"Location: {location} | Match: {score}/100",f"Why: {reasons}",f"Apply: {url}",""])
        html_parts.append(f"<h3>{html_escape(title)} — {html_escape(company)}</h3><p>Location: {html_escape(location)} | Match: {score}/100</p><p>{html_escape(reasons)}</p><p><a href=\"{html_escape(url,quote=True)}\">View original job</a></p>")
    message_id=await asyncio.to_thread(
        _send_message_sync,GMAIL_RECIPIENT_EMAIL,
        f"CKMHTO Job Finder: {len(jobs)} matching jobs",
        "\n".join(lines),"\n".join(html_parts),
    )
    return {"sent":True,"count":len(jobs),"message_id":message_id}


def html_escape(value,quote=False):
    return html.escape(value,quote=quote)
