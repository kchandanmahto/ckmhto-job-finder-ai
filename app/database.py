import sqlite3
from pathlib import Path
from app.config import DATABASE_PATH

def connect():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    db=sqlite3.connect(DATABASE_PATH); db.row_factory=sqlite3.Row
    return db

def init_db():
    with connect() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS jobs(
        id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, source_id TEXT NOT NULL,
        title TEXT NOT NULL, company TEXT, location TEXT, job_type TEXT, url TEXT NOT NULL,
        description TEXT, posted_at TEXT, remote INTEGER DEFAULT 0, match_score INTEGER DEFAULT 0,
        match_reasons TEXT DEFAULT '', first_seen_at TEXT NOT NULL, last_emailed_at TEXT,
        UNIQUE(source,source_id))''')
        c.execute("CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT, summary TEXT, skills TEXT, preferences TEXT, updated_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS resumes(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, file_name TEXT, extracted_text TEXT, skills TEXT, created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS saved_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER UNIQUE, saved_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL, status TEXT DEFAULT 'saved', applied_at TEXT, follow_up_at TEXT, recruiter TEXT, resume_id INTEGER, cover_letter TEXT, notes TEXT, updated_at TEXT, UNIQUE(job_id))")
        c.execute("CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER, kind TEXT NOT NULL, title TEXT, content TEXT, created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS search_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT, finished_at TEXT, fetched INTEGER, saved INTEGER, source_errors TEXT, status TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, title TEXT, message TEXT, created_at TEXT, read INTEGER DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, website TEXT, careers_url TEXT, verified INTEGER DEFAULT 0, last_checked_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS job_verification(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER UNIQUE, active INTEGER, reason TEXT, checked_at TEXT)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_jobs_match ON jobs(match_score DESC)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source,source_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status)")
        c.commit()

def save_job(j):
    with connect() as c:
        c.execute('''INSERT INTO jobs(source,source_id,title,company,location,job_type,url,description,
        posted_at,remote,match_score,match_reasons,first_seen_at)
        VALUES(:source,:source_id,:title,:company,:location,:job_type,:url,:description,
        :posted_at,:remote,:match_score,:match_reasons,:first_seen_at)
        ON CONFLICT(source,source_id) DO UPDATE SET title=excluded.title,company=excluded.company,
        location=excluded.location,job_type=excluded.job_type,url=excluded.url,description=excluded.description,
        posted_at=excluded.posted_at,remote=excluded.remote,match_score=excluded.match_score,
        match_reasons=excluded.match_reasons''',j); c.commit()

def list_jobs(limit=100,min_score=0):
    with connect() as c:
        return [dict(x) for x in c.execute("SELECT * FROM jobs WHERE match_score>=? ORDER BY match_score DESC,first_seen_at DESC LIMIT ?",(min_score,limit)).fetchall()]

def unemailed():
    with connect() as c:
        return [dict(x) for x in c.execute("SELECT * FROM jobs WHERE last_emailed_at IS NULL AND match_score>=45 ORDER BY match_score DESC LIMIT 30").fetchall()]

def mark_emailed(ids,stamp):
    with connect() as c:
        c.executemany("UPDATE jobs SET last_emailed_at=? WHERE id=?",[(stamp,i) for i in ids]); c.commit()

def stats():
    with connect() as c:
        return {"total":c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],
        "strong_matches":c.execute("SELECT COUNT(*) FROM jobs WHERE match_score>=75").fetchone()[0],
        "emailed":c.execute("SELECT COUNT(*) FROM jobs WHERE last_emailed_at IS NOT NULL").fetchone()[0]}


def get_profile():
    with connect() as c:
        row=c.execute("SELECT * FROM profiles WHERE id=1").fetchone()
        return dict(row) if row else {"id":1,"name":"","email":"","phone":"","summary":"","skills":"","preferences":""}


def save_profile(profile):
    now=datetime_now()
    with connect() as c:
        c.execute("""INSERT INTO profiles(id,name,email,phone,summary,skills,preferences,updated_at)
        VALUES(1,:name,:email,:phone,:summary,:skills,:preferences,:updated_at)
        ON CONFLICT(id) DO UPDATE SET name=excluded.name,email=excluded.email,phone=excluded.phone,
        summary=excluded.summary,skills=excluded.skills,preferences=excluded.preferences,updated_at=excluded.updated_at""",
        {**profile,"updated_at":now})
        c.commit()
    return get_profile()


def save_resume(name,file_name,text,skills=""):
    with connect() as c:
        cur=c.execute("INSERT INTO resumes(name,file_name,extracted_text,skills,created_at) VALUES(?,?,?,?,?)",
                      (name,file_name,text,skills,datetime_now()))
        c.commit()
        return cur.lastrowid


def list_resumes(limit=20):
    with connect() as c:
        return [dict(x) for x in c.execute("SELECT id,name,file_name,skills,created_at FROM resumes ORDER BY id DESC LIMIT ?",(limit,)).fetchall()]


def get_resume(resume_id):
    with connect() as c:
        row=c.execute("SELECT * FROM resumes WHERE id=?",(resume_id,)).fetchone()
        return dict(row) if row else None


def toggle_saved(job_id):
    with connect() as c:
        existing=c.execute("SELECT id FROM saved_jobs WHERE job_id=?",(job_id,)).fetchone()
        if existing:
            c.execute("DELETE FROM saved_jobs WHERE job_id=?",(job_id,))
            saved=False
        else:
            c.execute("INSERT INTO saved_jobs(job_id,saved_at) VALUES(?,?)",(job_id,datetime_now()))
            saved=True
        c.commit()
        return saved


def list_saved_jobs(limit=100):
    with connect() as c:
        return [dict(x) for x in c.execute(
            """SELECT j.* FROM saved_jobs s JOIN jobs j ON j.id=s.job_id
               ORDER BY j.match_score DESC, s.saved_at DESC LIMIT ?""",(limit,)).fetchall()]


def upsert_application(job_id,data):
    now=datetime_now()
    status=data.get("status","saved")
    applied_at=data.get("applied_at") or None
    if status=="applied" and not applied_at:
        applied_at=now
    fields={
        "job_id":job_id,"status":status,"applied_at":applied_at,
        "follow_up_at":data.get("follow_up_at"),"recruiter":data.get("recruiter",""),
        "resume_id":data.get("resume_id"),"cover_letter":data.get("cover_letter",""),
        "notes":data.get("notes",""),"updated_at":now,
    }
    with connect() as c:
        c.execute("""INSERT INTO applications(job_id,status,applied_at,follow_up_at,recruiter,resume_id,cover_letter,notes,updated_at)
        VALUES(:job_id,:status,:applied_at,:follow_up_at,:recruiter,:resume_id,:cover_letter,:notes,:updated_at)
        ON CONFLICT(job_id) DO UPDATE SET status=excluded.status,applied_at=excluded.applied_at,
        follow_up_at=excluded.follow_up_at,recruiter=excluded.recruiter,resume_id=excluded.resume_id,
        cover_letter=excluded.cover_letter,notes=excluded.notes,updated_at=excluded.updated_at""",fields)
        c.commit()
        row=c.execute("SELECT * FROM applications WHERE job_id=?",(job_id,)).fetchone()
        return dict(row)


def list_applications(limit=200,status=None):
    with connect() as c:
        if status:
            return [dict(x) for x in c.execute(
                """SELECT a.*,j.title,j.company,j.location,j.url,j.match_score FROM applications a
                   JOIN jobs j ON j.id=a.job_id WHERE a.status=? ORDER BY a.updated_at DESC LIMIT ?""",(status,limit)).fetchall()]
        return [dict(x) for x in c.execute(
            """SELECT a.*,j.title,j.company,j.location,j.url,j.match_score FROM applications a
               JOIN jobs j ON j.id=a.job_id ORDER BY a.updated_at DESC LIMIT ?""",(limit,)).fetchall()]


def save_document(job_id,kind,title,content):
    with connect() as c:
        cur=c.execute("INSERT INTO documents(job_id,kind,title,content,created_at) VALUES(?,?,?,?,?)",
                      (job_id,kind,title,content,datetime_now()))
        c.commit()
        return cur.lastrowid


def list_documents(job_id=None,limit=100):
    with connect() as c:
        if job_id:
            return [dict(x) for x in c.execute("SELECT * FROM documents WHERE job_id=? ORDER BY id DESC LIMIT ?",(job_id,limit)).fetchall()]
        return [dict(x) for x in c.execute("SELECT * FROM documents ORDER BY id DESC LIMIT ?",(limit,)).fetchall()]


def start_search_run(started):
    with connect() as c:
        cur=c.execute("INSERT INTO search_runs(started_at,status) VALUES(?,?)",(started,"running"))
        c.commit()
        return cur.lastrowid


def finish_search_run(run_id,finished,fetched,saved,source_errors,status="completed"):
    with connect() as c:
        c.execute("UPDATE search_runs SET finished_at=?,fetched=?,saved=?,source_errors=?,status=? WHERE id=?",
                  (finished,fetched,saved,source_errors,status,run_id))
        c.commit()


def list_search_runs(limit=50):
    with connect() as c:
        return [dict(x) for x in c.execute("SELECT * FROM search_runs ORDER BY id DESC LIMIT ?",(limit,)).fetchall()]


def add_notification(kind,title,message):
    with connect() as c:
        cur=c.execute("INSERT INTO notifications(kind,title,message,created_at) VALUES(?,?,?,?)",
                      (kind,title,message,datetime_now()))
        c.commit()
        return cur.lastrowid


def list_notifications(limit=50):
    with connect() as c:
        return [dict(x) for x in c.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT ?",(limit,)).fetchall()]


def mark_notification_read(notification_id):
    with connect() as c:
        c.execute("UPDATE notifications SET read=1 WHERE id=?",(notification_id,))
        c.commit()


def get_job(job_id):
    with connect() as c:
        row=c.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone()
        return dict(row) if row else None


def datetime_now():
    from datetime import datetime,timezone
    return datetime.now(timezone.utc).isoformat()
