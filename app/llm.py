import json
from groq import AsyncGroq
from app.config import GROQ_API_KEY,GROQ_MODEL


class GroqUnavailable(RuntimeError):
    pass


_last_test_result={"status":"not_tested","message":"Groq has not been tested in this session."}


def ai_configured():
    return bool(GROQ_API_KEY.strip())


def groq_status():
    last_result=dict(_last_test_result)
    configured=ai_configured()
    if not configured and last_result.get("status")=="connected":
        last_result={"status":"not_configured","message":"GROQ_API_KEY is not configured."}
    return {
        "configured":configured,
        "connected":configured and last_result.get("status")=="connected",
        "model":GROQ_MODEL,
        "last_test_result":last_result,
    }


def _new_client():
    return AsyncGroq(api_key=GROQ_API_KEY,timeout=30.0,max_retries=1)


async def test_ai_connection():
    global _last_test_result
    if not ai_configured():
        result={"status":"not_configured","message":"GROQ_API_KEY is not configured."}
        _last_test_result=result
        return {"connected":False,"reason":result["message"],"model":GROQ_MODEL}
    client=None
    try:
        client=_new_client()
        response=await client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role":"user","content":"Reply with exactly: connection ok"}],
            max_tokens=12,
            temperature=0,
        )
        answer=(response.choices[0].message.content or "").strip()
        result={"status":"connected","message":"Groq chat completion succeeded."}
        _last_test_result=result
        return {"connected":True,"model":GROQ_MODEL,"response":answer}
    except Exception as exc:
        result={"status":"disconnected","message":f"Groq request failed ({type(exc).__name__})."}
        _last_test_result=result
        return {"connected":False,"reason":result["message"],"model":GROQ_MODEL}
    finally:
        if client is not None:
            await client.close()


async def _complete(messages,as_json=False,system="You are a professional career assistant."):
    if not ai_configured():
        raise GroqUnavailable("Groq is not configured. Set GROQ_API_KEY in .env.")
    client=_new_client()
    try:
        request={
            "model":GROQ_MODEL,
            "messages":[{"role":"system","content":system},*messages],
            "temperature":0.2,
        }
        if as_json:
            request["response_format"]={"type":"json_object"}
        response=await client.chat.completions.create(**request)
        content=(response.choices[0].message.content or "").strip()
        if not content:
            raise GroqUnavailable("Groq returned an empty completion.")
        return content
    except GroqUnavailable:
        raise
    except Exception as exc:
        raise GroqUnavailable(f"Groq request failed ({type(exc).__name__}).") from None
    finally:
        await client.close()


async def groq_json(prompt,system="You are a precise career assistant."):
    content=await _complete([{"role":"user","content":prompt}],True,system)
    try:
        result=json.loads(content)
    except json.JSONDecodeError:
        raise GroqUnavailable("Groq returned invalid JSON.") from None
    if not isinstance(result,dict):
        raise GroqUnavailable("Groq returned an unexpected JSON response.")
    return result


async def groq_text(prompt,system="You are a professional career assistant."):
    return await _complete([{"role":"user","content":prompt}],False,system)
