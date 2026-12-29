from app.llm import groq_json,groq_text,GroqUnavailable
from app.matcher import score_job


async def semantic_match(job,resume_text="",profile=None):
    deterministic_score,reasons=score_job(job)
    if not resume_text:
        return {"score":deterministic_score,"reasons":reasons,"source":"deterministic","summary":"Resume text was not provided."}
    prompt=f"""Analyze this resume and job.
Return JSON with exactly these keys:
- score: integer 0-100
- reasons: array of short strings
- summary: short paragraph

Resume:
{resume_text[:12000]}

Job title: {job.get('title','')}
Company: {job.get('company','')}
Location: {job.get('location','')}
Description:
{(job.get('description') or '')[:12000]}

Blend evidence from role, skills, experience, location, and work mode. Penalize senior-only requirements for a junior candidate."""
    try:
        result=await groq_json(prompt)
        score=max(0,min(100,int(result.get("score",deterministic_score))))
        reasons=result.get("reasons",reasons)
        if not isinstance(reasons,list):
            reasons=[str(reasons)]
        reasons=[str(reason) for reason in reasons]
        return {"score":score,"reasons":reasons,"source":"groq","summary":result.get("summary","")}
    except Exception:
        return {"score":deterministic_score,"reasons":reasons,"source":"deterministic","summary":"Groq unavailable; deterministic matching was used."}


async def generate_cover_letter(job,resume_text,profile=None):
    prompt=f"""Write a concise professional cover letter.
Use only facts present in the resume. Do not invent experience.
Return plain text.

Candidate profile:
{resume_text[:12000]}

Job:
Title: {job.get('title','')}
Company: {job.get('company','')}
Location: {job.get('location','')}
Description: {(job.get('description') or '')[:12000]}"""
    return await groq_text(prompt)


async def generate_recruiter_message(job,resume_text,profile=None):
    prompt=f"""Write a concise, personalized LinkedIn recruiter message of 2-4 sentences.
Do not claim experience that is absent from the resume.
Use the candidate profile and job details.

Resume: {resume_text[:8000]}
Job title: {job.get('title','')}
Company: {job.get('company','')}
Description: {(job.get('description') or '')[:8000]}"""
    return await groq_text(prompt)


async def analyze_resume(resume_text,job=None):
    job_context=""
    if job:
        job_context=f"""Target job:
Title: {job.get('title','')}
Description: {(job.get('description') or '')[:12000]}"""
    prompt=f"""Analyze this resume.
Return JSON with exactly these keys:
- summary: short summary
- skills: array
- strengths: array
- gaps: array
- recommendations: array
- ats_keywords: array

Resume:
{resume_text[:12000]}

{job_context}"""
    try:
        result=await groq_json(prompt)
        result["source"]="groq"
        result["ai_available"]=True
        return result
    except GroqUnavailable:
        skills=[x for x in ["Python","FastAPI","LangGraph","LangChain","RAG","React","PostgreSQL","Docker","AI","Agentic AI"] if x.lower() in resume_text.lower()]
        return {"summary":"","skills":skills,"strengths":[],"gaps":[],"recommendations":[],"ats_keywords":skills,"source":"deterministic","ai_available":False,"message":"AI analysis unavailable; extracted keyword matches only."}


async def interview_prep(job,resume_text):
    prompt=f"""Create interview preparation content for this candidate and job.
Return JSON with exactly these keys:
- questions: array of 8 questions
- talking_points: array
- technical_topics: array
- preparation_plan: short array

Resume: {resume_text[:8000]}
Job title: {job.get('title','')}
Description: {(job.get('description') or '')[:12000]}"""
    return await groq_json(prompt)


async def run_langgraph_match(job,resume_text=""):
    try:
        from typing import TypedDict
        from langgraph.graph import StateGraph,START,END

        class MatchState(TypedDict,total=False):
            job:dict
            resume_text:str
            result:dict

        async def matching_node(state):
            return {"result":await semantic_match(state["job"],state["resume_text"])}

        graph=StateGraph(MatchState)
        graph.add_node("matching",matching_node)
        graph.add_edge(START,"matching")
        graph.add_edge("matching",END)
        compiled=graph.compile()
        final=await compiled.ainvoke({"job":job,"resume_text":resume_text})
        return final["result"]
    except Exception:
        return await semantic_match(job,resume_text)
