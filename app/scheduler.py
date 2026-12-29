from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from app.config import TIMEZONE,DAILY_SEARCH_HOUR,DAILY_SEARCH_MINUTE
from app.services import search_jobs
scheduler=AsyncIOScheduler(timezone=TIMEZONE)
async def daily_task(): await search_jobs(send_email=True)
def start():
    if not scheduler.running:
        scheduler.add_job(daily_task,CronTrigger(hour=DAILY_SEARCH_HOUR,minute=DAILY_SEARCH_MINUTE,timezone=TIMEZONE),
        id="daily-search",replace_existing=True,max_instances=1)
        scheduler.start()
def stop():
    if scheduler.running: scheduler.shutdown(wait=False)
