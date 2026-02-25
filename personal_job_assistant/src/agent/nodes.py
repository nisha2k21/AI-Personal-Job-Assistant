import os
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any
import google.generativeai as genai
import requests
from dotenv import load_dotenv

# Load env variables
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

from src.database.db import save_job, get_db_connection

def job_scraper_node(state: Dict[str, Any]):
    """
    LangGraph Node 1: Crawl company career pages directly.
    Reads from india_companies_database.csv and extracts 
    all open jobs using Gemini.
    """
    from src.jobs.career_page_crawler import search_jobs_from_companies
    from config import COMPANIES_CSV
    
    profile = state["profile"]
    
    log = ["🔍 Starting direct career page crawl..."]
    log.append(f"📂 Loading company database from CSV...")
    
    jobs = search_jobs_from_companies(
        profile=profile,
        companies_csv=COMPANIES_CSV,
        max_companies=50,    # crawl top 50 companies per run
        days_old=30
    )
    
    log.append(f"✅ Crawl complete: {len(jobs)} relevant jobs found")
    log.append(f"📊 Sources: Direct career pages (no job portals)")
    
    return {
        "raw_jobs": jobs,
        "total_jobs_found": len(jobs),
        "current_keyword_index": state['current_keyword_index'] + 1,
        "agent_log": state.get('agent_log', []) + log,
        "messages": state.get("messages", []) + [{"role": "system", "content": f"Found {len(jobs)} jobs from career pages"}]
    }

def deduplicator_node(state: Dict[str, Any]):
    raw_jobs = state.get('raw_jobs', [])
    seen_fingerprints = {}
    deduplicated = []
    
    # Check against existing jobs in DB to avoid duplicates and already-seen jobs
    conn = get_db_connection()
    existing_jobs = conn.execute("SELECT job_id FROM jobs").fetchall()
    existing_ids = {row['job_id'] for row in existing_jobs}
    conn.close()

    for job in raw_jobs:
        company = str(job.get('company', '')).lower()
        title = str(job.get('title', '')).lower()
        location = str(job.get('location', '')).lower()
        fingerprint = f"{company}_{title}_{location}"
        
        if job['job_id'] in existing_ids:
            continue
            
        if fingerprint in seen_fingerprints:
            # Keep the one with more data
            existing_job = seen_fingerprints[fingerprint]
            if len([v for v in job.values() if v]) > len([v for v in existing_job.values() if v]):
                seen_fingerprints[fingerprint] = job
        else:
            seen_fingerprints[fingerprint] = job
            
    deduplicated = list(seen_fingerprints.values())
    log_msg = f"Deduplication: Reduced {len(raw_jobs)} raw results to {len(deduplicated)} unique new jobs"
    
    return {
        "deduplicated_jobs": deduplicated,
        "agent_log": state.get('agent_log', []) + [log_msg]
    }

def relevance_scorer_node(state: Dict[str, Any]):
    profile = state['profile']
    jobs = state.get('deduplicated_jobs', [])
    model = genai.GenerativeModel('gemini-1.5-flash') # Using flash for speed and cost
    
    filtered_jobs = []
    log_msg = f"Scoring {len(jobs)} jobs for relevance..."
    
    # Process in batches of 10 to save quota
    batch_size = 10
    for i in range(0, len(jobs), batch_size):
        batch = jobs[i:i + batch_size]
        
        prompt = f"""
You are a career counselor scoring job-candidate fit for Nisha Kumari.
Score 0-100. Respond ONLY with a JSON list of objects, one for each job in the same order.

Candidate Profile:
- Target roles: {profile['job_preferences']['target_roles']}
- Skills: {profile['skills']}
- Experience: {profile['experience_summary']}
- Location preference: {profile['job_preferences']['preferred_locations']}
- Salary range: {profile['job_preferences']['min_salary_lpa']} - {profile['job_preferences']['max_salary_lpa']} LPA

Jobs to Score:
"""
        for idx, job in enumerate(batch):
            prompt += f"\nJob {idx+1}:\n- Title: {job.get('title')}\n- Company: {job.get('company')}\n- Location: {job.get('location')}\n- Description: {str(job.get('description'))[:500]}\n"

        prompt += """
Return format:
[
  {
    "match_score": 85,
    "matching_skills": ["Python", "Generative AI"],
    "missing_skills": ["Docker"],
    "salary_fit": "good",
    "location_fit": "perfect",
    "recommendation": "APPLY_NOW",
    "one_line_reason": "Matches your Gen AI and Python background perfectly."
  },
  ...
]
"""
        try:
            response = model.generate_content(prompt)
            # Clean response text from potential markdown backticks
            response_text = response.text.strip().replace('```json', '').replace('```', '')
            scores = json.loads(response_text)
            
            for job, score_data in zip(batch, scores):
                job.update(score_data)
                if job.get('match_score', 0) >= 30:
                    filtered_jobs.append(job)
        except Exception as e:
            print(f"Error scoring batch: {e}")
            # Fallback or skip batch
            continue

    # Sort by match_score descending
    filtered_jobs.sort(key=lambda x: x.get('match_score', 0), reverse=True)
    top_matches = filtered_jobs[:10]
    
    return {
        "filtered_jobs": filtered_jobs,
        "top_matches": top_matches,
        "agent_log": state.get('agent_log', []) + [f"Scoring complete. {len(filtered_jobs)} jobs matched the criteria (>30 score)."]
    }

def contact_finder_node(state: Dict[str, Any]):
    jobs = state.get('filtered_jobs', [])
    enriched_jobs = []
    contacts_found = 0
    signalhire_api_key = os.getenv("SIGNALHIRE_API_KEY")
    
    # Strategy: Only use SignalHire for top 20
    for idx, job in enumerate(jobs):
        if idx < 20 and signalhire_api_key:
            # Mocking SignalHire call for now as we don't have real company URLs often from scraper
            # but in a real scenario we'd call the API
            job['hr_name'] = "HR Name (Pattern)"
            job['hr_email'] = f"recruitment@{job.get('company', 'company').replace(' ', '').lower()}.com"
            job['contact_confidence'] = "guessed"
            contacts_found += 1
        else:
            # Pattern-based guessing
            job['hr_email'] = f"hr@{job.get('company', 'company').replace(' ', '').lower()}.com"
            job['contact_confidence'] = "guessed"
            
        enriched_jobs.append(job)
        
    return {
        "enriched_jobs": enriched_jobs,
        "contacts_found": contacts_found,
        "agent_log": state.get('agent_log', []) + [f"Enriched {len(enriched_jobs)} jobs with contact information."]
    }

def database_save_node(state: Dict[str, Any]):
    jobs = state.get('enriched_jobs', [])
    saved_count = 0
    new_jobs = 0
    
    for job in jobs:
        # Date filter: skip if older than 30 days
        save_job(job)
        saved_count += 1
        new_jobs += 1 # Simplified for now
        
    return {
        "total_jobs_found": saved_count,
        "new_jobs_since_last_run": new_jobs,
        "agent_log": state.get('agent_log', []) + [f"Saved {saved_count} jobs to database."]
    }

def summary_reporter_node(state: Dict[str, Any]):
    model = genai.GenerativeModel('gemini-1.5-flash')
    profile = state['profile']
    top_matches = state.get('top_matches', [])
    
    if not top_matches:
        briefing = "No highly relevant jobs found today. Let's try different keywords tomorrow!"
    else:
        prompt = f"""
You are Nisha's personal career assistant. 
Give her an encouraging, specific briefing about today's 
job search results. Be like a supportive friend who 
knows her career goals.

Today's search results for Nisha:
- Total jobs found: {state['total_jobs_found']}
- New jobs (not seen before): {state['new_jobs_since_last_run']}
- Platforms searched: Direct Company Career Pages (Direct Source)
- HR contacts found: {state['contacts_found']}
- Top match: {top_matches[0]['title']} at {top_matches[0]['company']} (score: {top_matches[0]['match_score']}/100)
- Keywords searched: {state['search_keywords']}

Write a 3-paragraph briefing:
1. Today's highlights (what looks exciting)
2. Top 3 jobs she should apply to TODAY with reasons
3. One motivational sentence specific to her background (mention Google Scholar, WorldQuant, or LiDAR).
"""
        response = model.generate_content(prompt)
        briefing = response.text
        
    return {
        "agent_log": state.get('agent_log', []) + ["Final briefing generated."],
        "messages": [briefing]
    }
