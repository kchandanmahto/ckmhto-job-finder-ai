import httpx
import asyncio
from bs4 import BeautifulSoup
from app.config import ADZUNA_APP_ID,ADZUNA_APP_KEY,CAREER_PAGE_URLS,RSS_FEED_URLS


async def get_with_retry(client,url,params=None,retries=2):
    last_error=None
    for attempt in range(retries+1):
        try:
            response=await client.get(url,params=params)
            response.raise_for_status()
            return response
        except Exception as exc:
            last_error=exc
            if attempt<retries:
                await asyncio.sleep(0.5*(attempt+1))
    raise last_error

async def fetch_sources():
    found=[]; errors=[]
    async with httpx.AsyncClient(timeout=20,headers={"User-Agent":"CKMHTO-Job-Finder/1.0"}) as client:
        try:
            r=await get_with_retry(client,"https://www.arbeitnow.com/api/job-board-api")
            for x in r.json().get("data",[]):
                url=x.get("url","")
                found.append(dict(source="Arbeitnow",source_id=str(x.get("slug") or url),title=x.get("title") or "Untitled",
                company=x.get("company_name") or "Not specified",location=x.get("location") or ("Remote" if x.get("remote") else ""),
                job_type=", ".join(x.get("job_types") or []),url=url,description=(x.get("description") or "")[:12000],
                posted_at=x.get("created_at") or "",remote=bool(x.get("remote"))))
        except Exception as e: errors.append("Arbeitnow: "+str(e))
        try:
            r=await get_with_retry(client,"https://remotive.com/api/remote-jobs",params={"limit":100})
            for x in r.json().get("jobs",[]):
                url=x.get("url","")
                found.append(dict(source="Remotive",source_id=str(x.get("id") or url),title=x.get("title") or "Untitled",
                company=x.get("company_name") or "Not specified",location=x.get("candidate_required_location") or "Remote",
                job_type=x.get("job_type") or "",url=url,description=(x.get("description") or "")[:12000],
                posted_at=x.get("publication_date") or "",remote=True))
        except Exception as e: errors.append("Remotive: "+str(e))
        if ADZUNA_APP_ID and ADZUNA_APP_KEY:
            try:
                r=await get_with_retry(client,"https://api.adzuna.com/v1/api/jobs/in/search/1",
                params={"app_id":ADZUNA_APP_ID,"app_key":ADZUNA_APP_KEY,"results_per_page":50,"what":"AI Engineer Python FastAPI"})
                for x in r.json().get("results",[]):
                    url=x.get("redirect_url","")
                    found.append(dict(source="Adzuna",source_id=str(x.get("id") or url),title=x.get("title") or "Untitled",
                    company=(x.get("company") or {}).get("display_name","Not specified"),
                    location=(x.get("location") or {}).get("display_name",""),job_type=x.get("contract_type") or "",
                    url=url,description=x.get("description",""),posted_at=x.get("created",""),
                    remote="remote" in (x.get("location") or {}).get("display_name","").lower()))
            except Exception as e: errors.append("Adzuna: "+str(e))
        for feed_url in [x.strip() for x in RSS_FEED_URLS.split(",") if x.strip()]:
            try:
                r=await get_with_retry(client,feed_url)
                soup=BeautifulSoup(r.text,"xml")
                for item in soup.find_all(["item","entry"])[:100]:
                    title=(item.find("title").get_text(" ",strip=True) if item.find("title") else "Untitled")
                    link=item.find("link")
                    url=link.get("href","") if link and link.has_attr("href") else (link.get_text(strip=True) if link else "")
                    if not url:
                        continue
                    source_id=url
                    description=(item.find("description") or item.find("summary"))
                    published=item.find(["pubDate","published","updated"])
                    found.append(dict(source="RSS",source_id=source_id,title=title or "Untitled",
                    company="Not specified",location="Not specified",job_type="",
                    url=url,description=description.get_text(" ",strip=True)[:12000] if description else "",
                    posted_at=published.get_text(strip=True) if published else "",remote=False))
            except Exception as e: errors.append("RSS: "+str(e))
        for career_url in [x.strip() for x in CAREER_PAGE_URLS.split(",") if x.strip()]:
            try:
                r=await get_with_retry(client,career_url)
                soup=BeautifulSoup(r.text,"html.parser")
                domain=career_url.split("/")[2] if "/" in career_url else career_url
                for link in soup.find_all("a",href=True):
                    text=link.get_text(" ",strip=True)
                    href=link["href"]
                    if not text or len(text)<8:
                        continue
                    lower=(text+" "+href).lower()
                    if not any(k in lower for k in ("job","career","engineer","developer","intern","vacancy","opening")):
                        continue
                    from urllib.parse import urljoin
                    url=urljoin(career_url,href)
                    found.append(dict(source="CompanyCareer",source_id=url,title=text[:300],
                    company=domain,location="Not specified",job_type="",url=url,
                    description=text[:12000],posted_at="",remote="remote" in lower))
            except Exception as e: errors.append("CompanyCareer: "+str(e))
    return found,errors
