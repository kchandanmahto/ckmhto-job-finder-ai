from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI,Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import UploadFile,File,Header
from fastapi.responses import RedirectResponse,PlainTextResponse
from fastapi import HTTPException
from pydantic import BaseModel,Field
from typing import Literal
from app.config import APP_NAME
from app.database import (
 init_db,list_jobs,stats,get_profile,save_profile,save_resume,list_resumes,get_resume,
 toggle_saved,list_saved_jobs,upsert_application,list_applications,save_document,list_documents,
 list_search_runs,list_notifications,mark_notification_read,get_job,add_notification,
)
from app.scheduler import start,stop
from app.services import search_jobs
from app.mailer import configured,send_digest,test_email_connection
from app.llm import ai_configured,test_ai_connection
from app.resume import extract_resume_text
from app.agents import run_langgraph_match,generate_cover_letter,generate_recruiter_message,analyze_resume,interview_prep
from app.gmail import (
    create_authorization_url,complete_authorization,test_gmail_connection,
    send_test_email,oauth_status,GmailUnavailable,
)
from app.llm import groq_status,GroqUnavailable


class OAuthCallbackLogFilter(logging.Filter):
    def filter(self,record):
        if isinstance(record.args,tuple):
            args=list(record.args)
            for index,value in enumerate(args):
                if isinstance(value,str) and "/api/integrations/gmail/callback" in value:
                    args[index]="/api/integrations/gmail/callback"
            record.args=tuple(args)
        return True


logging.getLogger("uvicorn.access").addFilter(OAuthCallbackLogFilter())


class ProfileRequest(BaseModel):
    name:str=Field(default="",max_length=200)
    email:str=Field(default="",max_length=320)
    phone:str=Field(default="",max_length=50)
    summary:str=Field(default="",max_length=5000)
    skills:str=Field(default="",max_length=5000)
    preferences:str=Field(default="",max_length=10000)


class ApplicationRequest(BaseModel):
    status:Literal["saved","researched","applied","screening","interview","offer","rejected","withdrawn"]="saved"
    applied_at:str=Field(default="",max_length=100)
    follow_up_at:str=Field(default="",max_length=100)
    recruiter:str=Field(default="",max_length=300)
    resume_id:int|None=None
    cover_letter:str=Field(default="",max_length=50000)
    notes:str=Field(default="",max_length=10000)

@asynccontextmanager
async def lifespan(app):
    init_db(); start()
    yield
    stop()

app=FastAPI(title=APP_NAME,version="1.0.0",lifespan=lifespan)
app.mount("/static",StaticFiles(directory="app/static"),name="static")
templates=Jinja2Templates(directory="app/templates")

@app.get("/",response_class=HTMLResponse)
async def home(request:Request):
    return templates.TemplateResponse("index.html",{"request":request,"email_ready":configured()})
@app.get("/api/jobs")
async def jobs(limit:int=100,min_score:int=0):
    return {"jobs":list_jobs(max(1,min(limit,300)),max(0,min(min_score,100)))}
@app.get("/api/stats")
async def get_stats(): return {**stats(),"email_configured":configured()}
@app.post("/api/search")
async def search(): return await search_jobs(False)
@app.post("/api/email-digest")
async def digest(): return await send_digest()
@app.get("/health")
async def health(): return {"status":"ok","app":APP_NAME}


@app.get("/api/status")
async def status():
    return {"groq_configured":ai_configured(),"email_configured":configured()}


@app.get("/api/ai/test")
async def ai_test(): return await test_ai_connection()


@app.get("/api/email/test")
async def email_test(): return await test_email_connection()


@app.get("/api/integrations/status")
async def integrations_status():
    return {"groq":groq_status(),"gmail":oauth_status(),"smtp":{"configured":configured()}}


@app.post("/api/integrations/groq/test")
async def integrations_groq_test():
    return await test_ai_connection()


@app.get("/api/integrations/gmail/connect")
async def integrations_gmail_connect():
    try:
        return {"authorization_url":create_authorization_url()}
    except GmailUnavailable as exc:
        raise HTTPException(status_code=400,detail=str(exc)) from None


@app.get("/api/integrations/gmail/callback",response_class=HTMLResponse)
async def integrations_gmail_callback(request:Request,state:str="",code:str="",error:str=""):
    if error:
        return HTMLResponse("<h2>Gmail connection was not completed.</h2><p>Return to the dashboard and try Connect Gmail again.</p>",status_code=400)
    if not state or not code:
        return HTMLResponse("<h2>Gmail authorization response was incomplete.</h2>",status_code=400)
    try:
        complete_authorization(state,str(request.url))
        return RedirectResponse("/?gmail_connected=1",status_code=303)
    except GmailUnavailable as exc:
        return HTMLResponse(f"<h2>Gmail connection failed</h2><p>{str(exc)}</p>",status_code=400)


@app.post("/api/integrations/gmail/test")
async def integrations_gmail_test():
    return await test_gmail_connection()


@app.post("/api/integrations/gmail/send-test")
async def integrations_gmail_send_test(user_confirmed:str=Header(default="",alias="X-User-Confirmed")):
    if user_confirmed.lower()!="true":
        raise HTTPException(status_code=428,detail="Explicit user confirmation is required to send one test email.")
    return await send_test_email()


@app.get("/api/profile")
async def profile(): return get_profile()


@app.put("/api/profile")
async def update_profile(data:ProfileRequest): return save_profile(data.model_dump())


@app.post("/api/resume")
async def upload_resume(file:UploadFile=File(...),name:str=""):
    try:
        content=await file.read(10*1024*1024+1)
        if len(content)>10*1024*1024:
            return {"saved":False,"reason":"Resume exceeds the 10 MB limit"}
        text=extract_resume_text(file.filename or "resume",content)
        if not text:
            return {"saved":False,"reason":"No text could be extracted from the resume."}
        resume_id=save_resume(name or file.filename or "Resume",file.filename or "",text)
        analysis=await analyze_resume(text)
        return {"saved":True,"id":resume_id,"text_length":len(text),"analysis":analysis}
    except ValueError as exc:
        return {"saved":False,"reason":str(exc)}
    except Exception:
        return {"saved":False,"reason":"Resume parsing failed. Verify that the file is a valid PDF or DOCX."}


@app.post("/api/resume/text")
async def save_resume_text(payload:dict):
    text=(payload.get("text") or "").strip()
    name=(payload.get("name") or "Pasted resume").strip()
    if not text:
        return {"saved":False,"reason":"Resume text is required."}
    if len(text)>200000:
        return {"saved":False,"reason":"Pasted resume text exceeds the 200 KB limit."}
    resume_id=save_resume(name,"pasted-text.txt",text,payload.get("skills",""))
    analysis=await analyze_resume(text)
    return {"saved":True,"id":resume_id,"text_length":len(text),"analysis":analysis}


@app.get("/api/resumes")
async def resumes(): return {"resumes":list_resumes()}


@app.get("/api/resumes/{resume_id}")
async def resume_detail(resume_id:int):
    resume=get_resume(resume_id)
    return resume or {"error":"Resume not found"}


@app.post("/api/jobs/{job_id}/save")
async def save_job_toggle(job_id:int):
    if not get_job(job_id):
        return {"saved":False,"reason":"Job not found"}
    saved=toggle_saved(job_id)
    return {"saved":saved}


@app.get("/api/saved-jobs")
async def saved_jobs(limit:int=100):
    return {"jobs":list_saved_jobs(max(1,min(limit,300)))}


@app.get("/api/applications")
async def applications(status:str=""):
    return {"applications":list_applications(status=status or None)}


@app.put("/api/applications/{job_id}")
async def application_update(job_id:int,data:ApplicationRequest):
    if not get_job(job_id):
        return {"error":"Job not found"}
    return upsert_application(job_id,data.model_dump())


@app.post("/api/jobs/{job_id}/match")
async def match_job(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    return await run_langgraph_match(job,(resume or {}).get("extracted_text",""))


@app.post("/api/jobs/{job_id}/cover-letter")
async def cover_letter(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    try:
        content=await generate_cover_letter(job,(resume or {}).get("extracted_text",""),get_profile())
    except GroqUnavailable as exc:
        raise HTTPException(status_code=503,detail=str(exc)) from None
    document_id=save_document(job_id,"cover_letter","Cover letter",content)
    add_notification("document","Cover letter generated",f"A cover letter was generated for {job['title']}.")
    return {"id":document_id,"content":content}


@app.post("/api/jobs/{job_id}/recruiter-message")
async def recruiter_message(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    try:
        content=await generate_recruiter_message(job,(resume or {}).get("extracted_text",""),get_profile())
    except GroqUnavailable as exc:
        raise HTTPException(status_code=503,detail=str(exc)) from None
    document_id=save_document(job_id,"recruiter_message","Recruiter message",content)
    return {"id":document_id,"content":content}


@app.post("/api/jobs/{job_id}/resume-analysis")
async def resume_analysis(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    return await analyze_resume((resume or {}).get("extracted_text",""),job)


@app.post("/api/jobs/{job_id}/interview-prep")
async def interview_prep_endpoint(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    try:
        content=await interview_prep(job,(resume or {}).get("extracted_text",""))
    except GroqUnavailable as exc:
        raise HTTPException(status_code=503,detail=str(exc)) from None
    document_id=save_document(job_id,"interview_prep","Interview preparation",str(content))
    return {"id":document_id,"content":content}


@app.get("/api/documents")
async def documents(job_id:int|None=None):
    return {"documents":list_documents(job_id)}


@app.get("/api/search-history")
async def search_history(limit:int=50):
    return {"runs":list_search_runs(max(1,min(limit,200)))}


@app.get("/api/notifications")
async def notifications(limit:int=50):
    return {"notifications":list_notifications(max(1,min(limit,200)))}


@app.post("/api/notifications/{notification_id}/read")
async def notification_read(notification_id:int):
    mark_notification_read(notification_id)
    return {"read":True}


@app.get("/api/health/details")
async def detailed_health():
    return {
        "status": "healthy",
        "application": APP_NAME,
        "version": "1.0.0",
        "services": {
            "database": "configured",
            "scheduler": "running",
            "api": "operational"
        }
    }