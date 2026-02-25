from apscheduler.schedulers.background import BackgroundScheduler
import time
import logging
from datetime import date
from config import PROFILE_JSON, COMPANIES_CSV
from src.profile.profile_manager import load_profile
from src.agent.graph import build_job_search_agent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_todays_company_batch() -> dict:
    """Return filter params based on day of week"""
    day = date.today().weekday()  # 0=Mon, 1=Tue...
    
    # 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
    schedule = {
        0: {"filter_priority": ["High"], "max_companies": 65},          # Monday
        1: {"filter_priority": ["Medium"], "max_companies": 50},        # Tuesday
        2: {"filter_priority": ["High"], "filter_ai_only": True},       # Wednesday
        3: {"filter_priority": ["High", "Medium"], "max_companies": 40},# Thursday
        4: {"filter_priority": ["High"], "max_companies": 65},          # Friday
        5: {"filter_priority": ["High"], "max_companies": 30},          # Saturday
        6: {"filter_priority": ["High"], "max_companies": 30},          # Sunday
    }
    return schedule.get(day, {"filter_priority": ["High"]})

def run_daily_job_search():
    logger.info("Starting scheduled daily job search...")
    profile = load_profile()
    
    agent = build_job_search_agent()
    initial_state = {
        "profile": profile,
        "search_keywords": profile.get('search_keywords', []),
        "current_keyword_index": 0,
        "total_keywords": len(profile.get('search_keywords', [])),
        "raw_jobs": [],
        "filtered_jobs": [],
        "deduplicated_jobs": [],
        "enriched_jobs": [],
        "search_complete": False,
        "contacts_found": 0,
        "total_jobs_found": 0,
        "new_jobs_since_last_run": 0,
        "top_matches": [],
        "agent_log": [],
        "messages": [],
    }
    
    try:
        agent.invoke(initial_state)
        logger.info("Scheduled job search complete.")
    except Exception as e:
        logger.error(f"Error in scheduled search: {e}")

def start_scheduler():
    scheduler = BackgroundScheduler()
    # Run every day at 9:00 AM
    scheduler.add_job(run_daily_job_search, 'cron', hour=9, minute=0)
    scheduler.start()
    logger.info("Scheduler started. Daily job search set for 09:00 AM.")
    return scheduler

if __name__ == "__main__":
    try:
        # For testing: run immediately
        run_daily_job_search()
        # Keep main thread alive
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
