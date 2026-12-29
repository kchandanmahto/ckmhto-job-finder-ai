import asyncio
import base64
import logging
from email import message_from_bytes
from types import SimpleNamespace
from unittest.mock import AsyncMock,MagicMock,patch

import pytest
from google.auth.exceptions import RefreshError

from fastapi.testclient import TestClient

from app import database,gmail,llm
from app.agents import (
    analyze_resume,generate_cover_letter,generate_recruiter_message,
    interview_prep,run_langgraph_match,semantic_match,
)


def test_groq_missing_credentials(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","")
    result=asyncio.run(llm.test_ai_connection())
    assert result["connected"] is False
    assert "not configured" in result["reason"]
    with pytest.raises(llm.GroqUnavailable):
        asyncio.run(llm.groq_text("hello"))


def test_groq_successful_completion(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","test-key")
    client=MagicMock()
    client.chat.completions.create=AsyncMock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"score":91,"reasons":["Python"]}'))]
    ))
    client.close=AsyncMock()
    monkeypatch.setattr(llm,"_new_client",lambda:client)
    result=asyncio.run(llm.groq_json("analyze"))
    assert result["score"]==91
    assert client.chat.completions.create.await_count==1
    assert client.close.await_count==1


def test_groq_connection_performs_real_completion_with_mock(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","test-key")
    client=MagicMock()
    client.chat.completions.create=AsyncMock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="connection ok"))]
    ))
    client.close=AsyncMock()
    monkeypatch.setattr(llm,"_new_client",lambda:client)
    result=asyncio.run(llm.test_ai_connection())
    assert result["connected"] is True
    assert result["response"]=="connection ok"
    assert client.chat.completions.create.await_count==1


def test_groq_failure_is_redacted(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","do-not-leak")
    client=MagicMock()
    client.chat.completions.create=AsyncMock(side_effect=RuntimeError("do-not-leak"))
    client.close=AsyncMock()
    monkeypatch.setattr(llm,"_new_client",lambda:client)
    with pytest.raises(llm.GroqUnavailable) as error:
        asyncio.run(llm.groq_text("test"))
    assert "do-not-leak" not in str(error.value)


def test_langgraph_calls_groq(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","test-key")
    with patch("app.agents.groq_json",new=AsyncMock(return_value={
        "score":88,"reasons":["Skills align"],"summary":"Relevant experience."
    })) as completion:
        result=asyncio.run(run_langgraph_match(
            {"title":"AI Engineer","description":"Python and RAG","location":"Remote","remote":True},
            "Python RAG engineer",
        ))
    assert result["source"]=="groq"
    assert result["score"]==88
    completion.assert_awaited_once()


def test_resume_job_and_document_ai_workflows_are_sdk_backed(monkeypatch):
    job={"title":"Backend Engineer","company":"Example","location":"Remote","description":"Python APIs"}
    resume="Python backend developer with FastAPI experience"
    json_result={"score":90,"reasons":["Python"],"summary":"Strong fit","skills":["Python"],"strengths":[],"gaps":[],"recommendations":[],"ats_keywords":["FastAPI"],"questions":["Explain an API design."]}
    async def run():
        with patch("app.agents.groq_json",new=AsyncMock(return_value=json_result)) as json_call,patch(
            "app.agents.groq_text",new=AsyncMock(return_value="AI-generated draft")) as text_call:
            match=await semantic_match(job,resume)
            analysis=await analyze_resume(resume,job)
            cover=await generate_cover_letter(job,resume)
            recruiter=await generate_recruiter_message(job,resume)
            prep=await interview_prep(job,resume)
            return match,analysis,cover,recruiter,prep,json_call,text_call
    match,analysis,cover,recruiter,prep,json_call,text_call=asyncio.run(run())
    assert match["source"]=="groq" and match["score"]==90
    assert analysis["source"]=="groq" and analysis["ai_available"] is True
    assert cover==recruiter=="AI-generated draft"
    assert prep["questions"]==["Explain an API design."]
    assert json_call.await_count==3
    assert text_call.await_count==2


def test_gmail_oauth_configuration_detection(tmp_path,monkeypatch):
    secret_file=tmp_path/"credentials.json"
    monkeypatch.setattr(gmail,"GOOGLE_CLIENT_SECRETS_FILE",str(secret_file))
    monkeypatch.setattr(gmail,"GMAIL_SENDER_EMAIL","sender@example.com")
    monkeypatch.setattr(gmail,"GMAIL_RECIPIENT_EMAIL","recipient@example.com")
    monkeypatch.setattr(type(secret_file),"is_file",lambda self:True)
    status=gmail.oauth_configuration()
    assert status["configured"] is True
    assert gmail.GMAIL_SCOPES==["https://www.googleapis.com/auth/gmail.send"]


def test_gmail_missing_oauth_configuration(tmp_path,monkeypatch):
    monkeypatch.setattr(gmail,"GOOGLE_CLIENT_SECRETS_FILE",str(tmp_path/"missing.json"))
    monkeypatch.setattr(gmail,"GMAIL_SENDER_EMAIL","")
    monkeypatch.setattr(gmail,"GMAIL_RECIPIENT_EMAIL","")
    assert gmail.oauth_configuration()["configured"] is False
    result=asyncio.run(gmail.test_gmail_connection())
    assert result["connected"] is False
    assert "missing" in result["reason"]


def test_gmail_authorization_url_and_callback(monkeypatch):
    credentials=MagicMock()
    credentials.scopes=[gmail.GMAIL_SEND_SCOPE]
    flow=MagicMock()
    flow.authorization_url.return_value=("https://accounts.google.test/auth","state-123")
    flow.credentials=credentials
    monkeypatch.setattr(gmail,"_new_flow",lambda state=None:flow)
    monkeypatch.setattr(gmail,"_write_token",MagicMock())
    assert gmail.create_authorization_url()=="https://accounts.google.test/auth"
    gmail.complete_authorization("state-123","http://localhost/callback?code=code&state=state-123")
    flow.fetch_token.assert_called_once()
    gmail._write_token.assert_called_once_with(credentials)
    with pytest.raises(gmail.GmailUnavailable):
        gmail.complete_authorization("state-123","http://localhost/callback")


def test_gmail_expired_token_refresh_and_revocation(monkeypatch,tmp_path):
    token=tmp_path/"token.json"
    monkeypatch.setattr(gmail,"GOOGLE_TOKEN_FILE",str(token))
    monkeypatch.setattr(type(token),"is_file",lambda self:True)
    credentials=MagicMock(valid=False,expired=True,refresh_token="refresh",scopes=[gmail.GMAIL_SEND_SCOPE])
    credentials.refresh=MagicMock()
    credentials.valid=True
    monkeypatch.setattr(gmail.Credentials,"from_authorized_user_file",MagicMock(return_value=credentials))
    monkeypatch.setattr(gmail,"_write_token",MagicMock())
    assert gmail.authenticate_gmail() is credentials
    credentials.valid=False
    credentials.refresh.side_effect=RefreshError("private refresh error")
    with pytest.raises(gmail.GmailReconnectRequired) as error:
        gmail.authenticate_gmail()
    assert "private refresh error" not in str(error.value)


def test_gmail_service_initialization(monkeypatch):
    credentials=MagicMock()
    service=MagicMock()
    monkeypatch.setattr(gmail,"authenticate_gmail",lambda:credentials)
    with patch("app.gmail.build",return_value=service) as build:
        assert gmail.get_gmail_service() is service
    build.assert_called_once_with("gmail","v1",credentials=credentials,cache_discovery=False)


def test_gmail_send_request_returns_message_id(monkeypatch):
    monkeypatch.setattr(gmail,"GMAIL_SENDER_EMAIL","sender@example.com")
    send=MagicMock()
    send.execute.return_value={"id":"gmail-message-123"}
    service=MagicMock()
    service.users.return_value.messages.return_value.send.return_value=send
    monkeypatch.setattr(gmail,"get_gmail_service",lambda:service)
    message_id=gmail._send_message_sync(
        "recipient@example.com","Test subject","Plain content","<p>HTML content</p>"
    )
    assert message_id=="gmail-message-123"
    body=service.users.return_value.messages.return_value.send.call_args.kwargs["body"]
    assert "raw" in body
    service.users.return_value.messages.return_value.send.assert_called_once()
    decoded=base64.urlsafe_b64decode(body["raw"])
    email=message_from_bytes(decoded)
    assert email["To"]=="recipient@example.com"
    assert email.is_multipart()
    assert any(part.get_content_type()=="text/plain" for part in email.walk())
    assert any(part.get_content_type()=="text/html" for part in email.walk())


def test_gmail_test_email_error_is_safe(monkeypatch):
    monkeypatch.setattr(gmail,"GOOGLE_CLIENT_SECRETS_FILE","credentials.json")
    monkeypatch.setattr(gmail,"GMAIL_SENDER_EMAIL","sender@example.com")
    monkeypatch.setattr(gmail,"GMAIL_RECIPIENT_EMAIL","recipient@example.com")
    monkeypatch.setattr(type(gmail._project_path("credentials.json")),"is_file",lambda self:True)
    with patch("app.gmail._send_message_sync",side_effect=gmail.GmailUnavailable("safe failure")):
        result=asyncio.run(gmail.send_test_email())
    assert result["sent"] is False
    assert result["reason"]=="safe failure"
    assert "token" not in str(result).lower()


def test_integration_status_does_not_expose_secrets(monkeypatch):
    monkeypatch.setattr(llm,"GROQ_API_KEY","secret-value")
    status=llm.groq_status()
    assert "secret-value" not in str(status)
    assert "access_token" not in str(status)
    assert "refresh_token" not in str(status)


def test_oauth_callback_access_log_redacts_authorization_code():
    from app.main import OAuthCallbackLogFilter
    record=logging.LogRecord(
        "uvicorn.access",logging.INFO,"",0,"%s %s",
        ("GET","/api/integrations/gmail/callback?code=private-code&state=private-state"),
        None,
    )
    assert OAuthCallbackLogFilter().filter(record)
    rendered=record.getMessage()
    assert "private-code" not in rendered
    assert "private-state" not in rendered
    assert "/api/integrations/gmail/callback" in rendered


def test_integration_api_routes_are_safe_without_credentials(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"DATABASE_PATH",str(tmp_path/"audit.db"))
    from app.main import app
    import app.main as main
    monkeypatch.setattr(main,"start",lambda:None)
    monkeypatch.setattr(main,"stop",lambda:None)
    with TestClient(app) as client:
        status=client.get("/api/integrations/status")
        assert status.status_code==200
        payload=status.json()
        assert payload["groq"]["configured"] is False
        assert payload["gmail"]["oauth_configured"] is False
        assert "access_token" not in status.text
        assert client.post("/api/integrations/groq/test").status_code==200
        gmail_test=client.post("/api/integrations/gmail/test")
        assert gmail_test.status_code==200
        assert gmail_test.json()["connected"] is False
        blocked_send=client.post("/api/integrations/gmail/send-test")
        assert blocked_send.status_code==428
        send_test=client.post("/api/integrations/gmail/send-test",headers={"X-User-Confirmed":"true"})
        assert send_test.status_code==200
        assert send_test.json()["sent"] is False
        connect=client.get("/api/integrations/gmail/connect")
        assert connect.status_code==400
