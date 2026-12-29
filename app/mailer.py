import smtplib
from email.message import EmailMessage
from datetime import datetime,timezone
from app.config import SMTP_HOST,SMTP_PORT,SMTP_USERNAME,SMTP_PASSWORD,EMAIL_FROM,EMAIL_TO,SMTP_USE_TLS
from app.database import unemailed,mark_emailed

def configured():
    return all([SMTP_HOST,SMTP_USERNAME,SMTP_PASSWORD,EMAIL_FROM,EMAIL_TO])


def test_email_connection():
    if not configured():
        return {"connected":False,"reason":"SMTP settings are incomplete."}
    try:
        with smtplib.SMTP(SMTP_HOST,SMTP_PORT,timeout=25) as server:
            if SMTP_USE_TLS:
                server.starttls()
            server.login(SMTP_USERNAME,SMTP_PASSWORD)
        return {"connected":True,"reason":"Authenticated with the SMTP server."}
    except smtplib.SMTPAuthenticationError:
        return {"connected":False,"reason":"SMTP authentication failed. Verify the Gmail App Password."}
    except Exception as exc:
        return {"connected":False,"reason":f"SMTP connection failed: {type(exc).__name__}"}

def send_digest():
    if not configured(): return {"sent":False,"reason":"Email not configured. Fill SMTP settings in .env."}
    jobs=unemailed()
    if not jobs: return {"sent":False,"reason":"No new matching jobs to email."}
    msg=EmailMessage(); msg["Subject"]=f"CKMHTO Job Finder: {len(jobs)} matching jobs"
    msg["From"]=EMAIL_FROM; msg["To"]=EMAIL_TO
    lines=["Your matching job opportunities:",""]
    for j in jobs:
        lines += [f"{j['title']} — {j['company']}",f"Location: {j['location']} | Match: {j['match_score']}/100",
        f"Why: {j['match_reasons']}",f"Apply: {j['url']}",""]
    lines.append("Verify eligibility and details on the employer's original job page.")
    msg.set_content("\n".join(lines))
    with smtplib.SMTP(SMTP_HOST,SMTP_PORT,timeout=25) as s:
        if SMTP_USE_TLS: s.starttls()
        s.login(SMTP_USERNAME,SMTP_PASSWORD); s.send_message(msg)
    mark_emailed([j["id"] for j in jobs],datetime.now(timezone.utc).isoformat())
    return {"sent":True,"count":len(jobs)}
