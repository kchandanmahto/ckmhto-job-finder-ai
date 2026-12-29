from contextlib import asynccontextmanager
from fastapi import FastAPI,Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import UploadFile,File
from pydantic import BaseModel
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


class ProfileRequest(BaseModel):
    name:str=""
    email:str=""
    phone:str=""
    summary:str=""
    skills:str=""
    preferences:str=""


class ApplicationRequest(BaseModel):
    status:str="saved"
    applied_at:str=""
    follow_up_at:str=""
    recruiter:str=""
    resume_id:int|None=None
    cover_letter:str=""
    notes:str=""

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
async def digest(): return send_digest()
@app.get("/health")
async def health(): return {"status":"ok","app":APP_NAME}


@app.get("/api/status")
async def status():
    return {"groq_configured":ai_configured(),"email_configured":configured()}


@app.get("/api/ai/test")
async def ai_test(): return await test_ai_connection()


@app.get("/api/email/test")
async def email_test(): return test_email_connection()


@app.get("/api/profile")
async def profile(): return get_profile()


@app.put("/api/profile")
async def update_profile(data:ProfileRequest): return save_profile(data.model_dump())


@app.post("/api/resume")
async def upload_resume(file:UploadFile=File(...),name:str=""):
    try:
        content=await file.read()
        text=extract_resume_text(file.filename or "resume",content)
        if not text:
            return {"saved":False,"reason":"No text could be extracted from the resume."}
        resume_id=save_resume(name or file.filename or "Resume",file.filename or "",text)
        analysis=await analyze_resume(text)
        return {"saved":True,"id":resume_id,"text_length":len(text),"analysis":analysis}
    except ValueError as exc:
        return {"saved":False,"reason":str(exc)}


@app.post("/api/resume/text")
async def save_resume_text(payload:dict):
    text=(payload.get("text") or "").strip()
    name=(payload.get("name") or "Pasted resume").strip()
    if not text:
        return {"saved":False,"reason":"Resume text is required."}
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
    content=await generate_cover_letter(job,(resume or {}).get("extracted_text",""),get_profile())
    document_id=save_document(job_id,"cover_letter","Cover letter",content)
    add_notification("document","Cover letter generated",f"A cover letter was generated for {job['title']}.")
    return {"id":document_id,"content":content}


@app.post("/api/jobs/{job_id}/recruiter-message")
async def recruiter_message(job_id:int,resume_id:int|None=None):
    job=get_job(job_id)
    if not job:
        return {"error":"Job not found"}
    resume=get_resume(resume_id) if resume_id else None
    content=await generate_recruiter_message(job,(resume or {}).get("extracted_text",""),get_profile())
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
    content=await interview_prep(job,(resume or {}).get("extracted_text",""))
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
