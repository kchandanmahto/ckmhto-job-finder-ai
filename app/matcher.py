from app.config import JOB_ROLES,JOB_LOCATIONS,JOB_SKILLS,EXPERIENCE_KEYWORDS

def score_job(job):
    title=(job.get("title") or "").lower()
    desc=(job.get("description") or "").lower()
    loc=(job.get("location") or "").lower()
    text=f"{title} {desc}"; score=0; why=[]
    roles=[r for r in JOB_ROLES if any(w.lower() in title for w in r.split())]
    if roles: score+=35; why.append("Relevant role: "+", ".join(roles[:2]))
    skills=[s for s in JOB_SKILLS if s.lower() in text]
    if skills: score+=min(35,len(skills)*7); why.append("Skills: "+", ".join(skills[:5]))
    places=[x for x in JOB_LOCATIONS if x.lower() in loc or x.lower() in desc]
    if job.get("remote") or "remote" in loc or "remote" in desc: score+=20; why.append("Remote opportunity")
    elif places: score+=20; why.append("Preferred location: "+", ".join(places[:2]))
    else: score+=5
    levels=[x for x in EXPERIENCE_KEYWORDS if x in text]
    if levels: score+=10; why.append("Possible entry-level fit")
    if any(x in text for x in ["senior","staff engineer","principal","10+ years","8+ years"]):
        score-=25; why.append("Potentially senior-level; verify requirements")
    return max(0,min(100,score)),why
