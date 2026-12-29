import json
from app.llm import groq_json,groq_text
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
            reasons=reasons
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
    try:
        return await groq_text(prompt)
    except Exception:
        name=(profile or {}).get("name","") or "Candidate"
        return f"""Dear Hiring Team,\n\nI am interested in the {job.get('title','role')} position at {job.get('company','your organization')}. My experience includes the skills and technologies described in my resume, and I would appreciate the opportunity to discuss how I can contribute to your team.\n\nThank you for your consideration.\n\n{name}"""


async def generate_recruiter_message(job,resume_text,profile=None):
    prompt=f"""Write a concise, personalized LinkedIn recruiter message of 2-4 sentences.
Do not claim experience that is absent from the resume.
Use the candidate profile and job details.

Resume: {resume_text[:8000]}
Job title: {job.get('title','')}
Company: {job.get('company','')}
Description: {(job.get('description') or '')[:8000]}"""
    try:
        return await groq_text(prompt)
    except Exception:
        return f"Hello, I am interested in the {job.get('title','role')} role at {job.get('company','your company')}. I would be glad to share how my experience aligns with the role."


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
        return await groq_json(prompt)
    except Exception:
        skills=[x for x in ["Python","FastAPI","LangGraph","LangChain","RAG","React","PostgreSQL","Docker","AI","Agentic AI"] if x.lower() in resume_text.lower()]
        return {"summary":"Deterministic resume summary.","skills":skills,"strengths":[],"gaps":[],"recommendations":["Add measurable achievements.","Tailor the summary to the target role."],"ats_keywords":skills}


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
    try:
        return await groq_json(prompt)
    except Exception:
        title=job.get("title","the role")
        return {"questions":[f"Why are you interested in {title}?","Describe a project that demonstrates your strongest relevant skill.","Tell me about a difficult technical problem you solved."],"talking_points":[],"technical_topics":[],"preparation_plan":["Review the job description.","Prepare three project stories.","Practice technical fundamentals."]}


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
