import asyncio
import sqlite3
from unittest.mock import AsyncMock,patch
import httpx

from fastapi.testclient import TestClient

from app import database
from app.agents import run_langgraph_match
from app.resume import extract_resume_text
from app.services import search_jobs
from app.sources import get_with_retry


def setup_temp_database(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"DATABASE_PATH",str(tmp_path/"jobs.db"))
    database.init_db()


def test_resume_text_and_analysis(tmp_path,monkeypatch):
    setup_temp_database(tmp_path,monkeypatch)
    resume_id=database.save_resume("QA Resume","resume.txt","Python FastAPI PostgreSQL Docker")
    resume=database.get_resume(resume_id)
    assert resume["extracted_text"]
    assert "Python" in resume["extracted_text"]


def test_saved_job_and_application_workflow(tmp_path,monkeypatch):
    setup_temp_database(tmp_path,monkeypatch)
    job={
        "source":"Test","source_id":"1","title":"Python Backend Developer","company":"Test Co",
        "location":"Bengaluru","job_type":"Full-time","url":"https://example.com/jobs/1",
        "description":"Python FastAPI","posted_at":"","remote":0,"match_score":86,
        "match_reasons":"Relevant role","first_seen_at":"2026-01-01T00:00:00+00:00",
    }
    database.save_job(job)
    saved_job=database.list_jobs()[0]
    assert database.toggle_saved(saved_job["id"]) is True
    assert database.list_saved_jobs()[0]["id"]==saved_job["id"]
    application=database.upsert_application(saved_job["id"],{"status":"saved"})
    assert application["status"]=="saved"
    application=database.upsert_application(saved_job["id"],{"status":"interview","follow_up_at":"2026-02-01T10:00"})
    assert application["status"]=="interview"
    application=database.upsert_application(saved_job["id"],{"status":"offer"})
    assert application["status"]=="offer"


def test_mock_job_discovery_workflow(tmp_path,monkeypatch):
    setup_temp_database(tmp_path,monkeypatch)
    listings=[
        {"source":"Mock","source_id":"a","title":"Junior Python Developer","company":"Mock Co",
         "location":"Bengaluru","job_type":"Full-time","url":"https://example.com/jobs/a",
         "description":"Python FastAPI entry level","posted_at":"","remote":False},
        {"source":"Mock","source_id":"b","title":"Same listing","company":"Mock Co",
         "location":"Bengaluru","job_type":"Full-time","url":"https://example.com/jobs/a",
         "description":"Duplicate URL","posted_at":"","remote":False},
    ]
    async def run():
        with patch("app.services.fetch_sources",new=AsyncMock(return_value=(listings,[]))),patch(
            "app.services.send_digest",new=AsyncMock(return_value={"sent":False,"reason":"Email not requested"})):
            return await search_jobs(False)
    result=asyncio.run(run())
    assert result["fetched"]==1
    assert result["saved_or_updated"]==1
    assert len(database.list_jobs())==1
    assert database.list_search_runs()[0]["status"]=="completed"


def test_langgraph_falls_back_without_resume():
    job={"title":"Junior Python Developer","description":"Python FastAPI","location":"Bengaluru","remote":False}
    result=asyncio.run(run_langgraph_match(job,""))
    assert isinstance(result["score"],int)
    assert result["source"]=="deterministic"


def test_resume_formats_and_limits():
    assert extract_resume_text("resume.txt",b"Python FastAPI")== "Python FastAPI"
    try:
        extract_resume_text("resume.exe",b"malicious")
        assert False,"Unsupported format should be rejected"
    except ValueError:
        assert True
    try:
        extract_resume_text("resume.txt",b"x"* (10*1024*1024+1))
        assert False,"Oversize file should be rejected"
    except ValueError:
        assert True


def test_api_profile_and_resume_text(tmp_path,monkeypatch):
    setup_temp_database(tmp_path,monkeypatch)
    main=__import__("app.main",fromlist=["app"])
    monkeypatch.setattr(main,"start",lambda:None)
    monkeypatch.setattr(main,"stop",lambda:None)
    with TestClient(main.app) as client:
        profile=client.put("/api/profile",json={"name":"QA","email":"","phone":"","summary":"","skills":"Python","preferences":""})
        assert profile.status_code==200
        assert profile.json()["name"]=="QA"
        resume=client.post("/api/resume/text",json={"name":"Test","text":"Python FastAPI LangGraph"})
        assert resume.status_code==200
        assert resume.json()["saved"] is True
        invalid_status=client.put("/api/applications/1",json={"status":"not-a-status"})
        assert invalid_status.status_code==422


def test_source_retry_succeeds():
    attempts={"count":0}
    async def handler(request):
        attempts["count"]+=1
        if attempts["count"]<3:
            raise httpx.ConnectError("temporary",request=request)
        return httpx.Response(200,text="ok")

    async def run():
        transport=httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            response=await get_with_retry(client,"https://example.com/jobs",retries=2)
            return response

    response=asyncio.run(run())
    assert response.status_code==200
    assert attempts["count"]==3


def test_database_backup_integrity(tmp_path,monkeypatch):
    setup_temp_database(tmp_path,monkeypatch)
    backup=tmp_path/"backup.db"
    source=sqlite3.connect(str(tmp_path/"jobs.db"))
    destination=sqlite3.connect(str(backup))
    source.backup(destination)
    destination.close()
    source.close()
    with sqlite3.connect(str(backup)) as restored:
        assert restored.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
