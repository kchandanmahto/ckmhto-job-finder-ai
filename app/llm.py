import json
import httpx
from app.config import GROQ_API_KEY,GROQ_MODEL


GROQ_CHAT_URL="https://api.groq.com/openai/v1/chat/completions"


def ai_configured():
    return bool(GROQ_API_KEY)


async def test_ai_connection():
    if not GROQ_API_KEY:
        return {"connected":False,"reason":"GROQ_API_KEY is not configured."}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response=await client.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization":f"Bearer {GROQ_API_KEY}"},
            )
            response.raise_for_status()
            models=response.json().get("data",[])
            model_ids={str(x.get("id","")) for x in models}
            if GROQ_MODEL and GROQ_MODEL not in model_ids:
                return {
                    "connected":False,
                    "reason":f"Groq connection works, but model {GROQ_MODEL} is unavailable.",
                    "available_models":sorted(model_ids)[:20],
                }
            return {"connected":True,"model":GROQ_MODEL,"available_models":sorted(model_ids)[:20]}
    except httpx.HTTPStatusError as exc:
        return {"connected":False,"reason":f"Groq returned HTTP {exc.response.status_code}."}
    except Exception as exc:
        return {"connected":False,"reason":f"Groq connection failed: {type(exc).__name__}"}


async def groq_json(prompt,system="You are a precise career assistant."):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")
    async with httpx.AsyncClient(timeout=45) as client:
        response=await client.post(
            GROQ_CHAT_URL,
            headers={"Authorization":f"Bearer {GROQ_API_KEY}","Content-Type":"application/json"},
            json={
                "model":GROQ_MODEL,
                "messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
                "temperature":0.2,
                "response_format":{"type":"json_object"},
            },
        )
        response.raise_for_status()
        content=response.json()["choices"][0]["message"]["content"]
        return json.loads(content)


async def groq_text(prompt,system="You are a professional career assistant."):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")
    async with httpx.AsyncClient(timeout=45) as client:
        response=await client.post(
            GROQ_CHAT_URL,
            headers={"Authorization":f"Bearer {GROQ_API_KEY}","Content-Type":"application/json"},
            json={
                "model":GROQ_MODEL,
                "messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
                "temperature":0.3,
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
