import os
from dotenv import load_dotenv
load_dotenv()

def csv(name, default):
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]

APP_NAME=os.getenv("APP_NAME","CKMHTO Job Finder AI")
DATABASE_PATH=os.getenv("DATABASE_PATH","./data/jobs.db")
TIMEZONE=os.getenv("TIMEZONE","Asia/Kolkata")
DAILY_SEARCH_HOUR=int(os.getenv("DAILY_SEARCH_HOUR","8"))
DAILY_SEARCH_MINUTE=int(os.getenv("DAILY_SEARCH_MINUTE","0"))
JOB_ROLES=csv("JOB_ROLES","AI Engineer,Agentic AI Developer,Python Backend Developer,Full-Stack Developer")
JOB_LOCATIONS=csv("JOB_LOCATIONS","Bengaluru,Ranchi,Hyderabad,Delhi")
JOB_SKILLS=csv("JOB_SKILLS","Python,FastAPI,LangGraph,LangChain,RAG,React,Next.js,PostgreSQL,Docker")
EXPERIENCE_KEYWORDS=csv("EXPERIENCE_KEYWORDS","intern,junior,entry level,fresher,graduate")
SMTP_HOST=os.getenv("SMTP_HOST","")
SMTP_PORT=int(os.getenv("SMTP_PORT","587"))
SMTP_USERNAME=os.getenv("SMTP_USERNAME","")
SMTP_PASSWORD=os.getenv("SMTP_PASSWORD","")
EMAIL_FROM=os.getenv("EMAIL_FROM","")
EMAIL_TO=os.getenv("EMAIL_TO","")
SMTP_USE_TLS=os.getenv("SMTP_USE_TLS","true").lower()=="true"
ADZUNA_APP_ID=os.getenv("ADZUNA_APP_ID","")
ADZUNA_APP_KEY=os.getenv("ADZUNA_APP_KEY","")
CAREER_PAGE_URLS=os.getenv("CAREER_PAGE_URLS","")
RSS_FEED_URLS=os.getenv("RSS_FEED_URLS","")
GROQ_API_KEY=os.getenv("GROQ_API_KEY","").strip()
if GROQ_API_KEY.lower().startswith("your_"):
    GROQ_API_KEY=""
GROQ_MODEL=os.getenv("GROQ_MODEL","").strip()
if not GROQ_MODEL or GROQ_MODEL.lower().startswith("your_"):
    GROQ_MODEL="llama-3.3-70b-versatile"
GOOGLE_CLIENT_SECRETS_FILE=os.getenv("GOOGLE_CLIENT_SECRETS_FILE","credentials.json")
GOOGLE_TOKEN_FILE=os.getenv("GOOGLE_TOKEN_FILE","token.json")
GMAIL_SENDER_EMAIL=os.getenv("GMAIL_SENDER_EMAIL","")
GMAIL_RECIPIENT_EMAIL=os.getenv("GMAIL_RECIPIENT_EMAIL","")
GMAIL_REDIRECT_URI=os.getenv("GMAIL_REDIRECT_URI","http://127.0.0.1:8000/api/integrations/gmail/callback")
