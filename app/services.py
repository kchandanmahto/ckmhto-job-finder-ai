from datetime import datetime,timezone
from app.sources import fetch_sources
from app.matcher import score_job
from app.database import save_job,start_search_run,finish_search_run,add_notification
from urllib.parse import urlparse


def valid_job_url(url):
    if not url:
        return False
    parsed=urlparse(str(url).strip())
    return parsed.scheme in {"http","https"} and bool(parsed.netloc)
from app.mailer import send_digest

async def search_jobs(send_email=False):
    now=datetime.now(timezone.utc).isoformat()
    run_id=start_search_run(now)
    jobs,errors=await fetch_sources()
    unique={}
    for j in jobs:
        if not valid_job_url(j.get("url")):
            continue
        key=str(j.get("url")).strip()
        unique[key]=j
    jobs=list(unique.values())
    saved=0
    for j in jobs:
        if not j.get("url"): continue
        score,reasons=score_job(j)
        save_job({**j,"match_score":score,"match_reasons":"; ".join(reasons),"first_seen_at":now})
        saved+=1
    mail=await send_digest() if send_email else {"sent":False,"reason":"Email not requested"}
    finished=datetime.now(timezone.utc).isoformat()
    finish_search_run(run_id,finished,len(jobs),saved,"; ".join(errors) if errors else "")
    if saved:
        add_notification("search","Job search completed",f"Fetched {len(jobs)} listings and saved or updated {saved} valid listings.")
    return {"fetched":len(jobs),"saved_or_updated":saved,"source_errors":errors,"email":mail}
