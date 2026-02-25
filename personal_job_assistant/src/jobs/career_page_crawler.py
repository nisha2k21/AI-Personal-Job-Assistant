import requests
import random
import time
import concurrent.futures
import pandas as pd
from bs4 import BeautifulSoup
from datetime import datetime
import google.generativeai as genai
import os, re
from dotenv import load_dotenv
from config import COMPANIES_CSV

load_dotenv()

# Rotate user agents to avoid detection
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
]

genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
gemini = genai.GenerativeModel("gemini-1.5-flash")  

# ── CORE FUNCTION: Crawl ONE career page ─────────────────────────

def crawl_career_page(company_row: dict) -> list:
    """
    Crawl a single company's career page and extract all open jobs.
    """
    company  = company_row.get("company", "")
    url      = company_row.get("career_page", "")
    sector   = company_row.get("sector", "")
    hq       = company_row.get("hq", "")
    website  = company_row.get("website", "")
    priority = company_row.get("priority", "Medium")
    
    if not url or not url.startswith("http"):
        return []
    
    try:
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }
        
        response = requests.get(url, headers=headers, timeout=20, allow_redirects=True)
        
        if response.status_code == 403:
            headers["User-Agent"] = random.choice(USER_AGENTS)
            time.sleep(2)
            response = requests.get(url, headers=headers, timeout=20)
        
        if response.status_code not in [200, 201]:
            print(f"  [{company}] HTTP {response.status_code} — skipping")
            return []
            
        html = response.text
        
    except requests.exceptions.Timeout:
        print(f"  [{company}] TIMEOUT — skipping")
        return []
    except Exception as e:
        print(f"  [{company}] Error: {str(e)[:60]} — skipping")
        return []
    
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "meta", "noscript"]):
        tag.decompose()
    
    page_text = soup.get_text(separator="\n", strip=True)
    page_text_truncated = page_text[:8000]
    
    prompt = f"""
You are a job listing extractor. Read this career page content 
from {company} ({sector} company, HQ: {hq}) and extract ALL 
open job positions.

CAREER PAGE CONTENT:
{page_text_truncated}

Extract EVERY job listing you can find. For each job, extract:
- title: job title
- location: city/remote/hybrid
- job_type: full-time/part-time/contract/internship
- department: which team/department
- job_url: application link if visible, otherwise use "{url}"
- date_clue: any date hint ("posted today", "2 days ago", etc.)
- description_snippet: first 200 chars of job description if visible

RULES:
- Only include REAL job openings, not job categories or headers
- If page shows "No openings" or "Check back later" → return empty list
- Include ALL jobs regardless of whether they match AI/data roles
- If a field is not found, use empty string ""

Return ONLY a JSON array. No explanation. No markdown. 
Example format:
[
  {{
    "title": "Senior Data Scientist",
    "location": "Bengaluru",
    "job_type": "full-time",
    "department": "AI/ML",
    "job_url": "https://company.com/jobs/123",
    "date_clue": "3 days ago",
    "description_snippet": "We are looking for..."
  }}
]

If NO jobs found, return exactly: []
"""
    
    try:
        response = gemini.generate_content(prompt)
        raw = response.text.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        raw = raw.strip()
        
        if raw == "[]" or not raw:
            return []
        
        import json
        jobs_raw = json.loads(raw)
        if not isinstance(jobs_raw, list):
            return []
        
        now = datetime.now()
        enriched = []
        for job in jobs_raw:
            date_clue = job.get("date_clue", "").lower()
            if "today" in date_clue or "hour" in date_clue:
                days_old = 0
                date_posted = now.strftime("%Y-%m-%d")
            elif "yesterday" in date_clue:
                days_old = 1
                date_posted = (now - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            elif "day" in date_clue:
                nums = re.findall(r'\d+', date_clue)
                days_old = int(nums[0]) if nums else 7
                date_posted = (now - pd.Timedelta(days=days_old)).strftime("%Y-%m-%d")
            elif "week" in date_clue:
                nums = re.findall(r'\d+', date_clue)
                days_old = int(nums[0]) * 7 if nums else 7
                date_posted = (now - pd.Timedelta(days=days_old)).strftime("%Y-%m-%d")
            elif "month" in date_clue:
                days_old = 25
                date_posted = (now - pd.Timedelta(days=25)).strftime("%Y-%m-%d")
            else:
                days_old = 14
                date_posted = (now - pd.Timedelta(days=14)).strftime("%Y-%m-%d")
            
            if days_old > 30:
                continue
            
            import uuid
            job_url = job.get("job_url", url)
            job_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"direct_{company}_{job_url}_{job.get('title')}"))

            enriched.append({
                "job_id": job_id,
                "title": job.get("title", ""),
                "location": job.get("location", hq),
                "job_type": job.get("job_type", "full-time"),
                "department": job.get("department", ""),
                "job_url": job_url,
                "description_snippet": job.get("description_snippet", ""),
                "company": company,
                "company_url": website,
                "career_page": url,
                "sector": sector,
                "hq": hq,
                "priority": priority,
                "date_posted": date_posted,
                "days_old": days_old,
                "source": "direct_career_page",
                "scraped_at": now.isoformat(),
                "match_score": None,
                "recommendation": None,
                "matching_skills": [],
                "missing_skills": [],
                "one_line_reason": "",
                "hr_name": "",
                "hr_email": "",
                "hr_linkedin": "",
            })
        
        if enriched:
            print(f"  ✅ [{company}] Found {len(enriched)} jobs")
        return enriched
        
    except Exception as e:
        print(f"  [{company}] Crawler error: {str(e)[:80]}")
        return []

def crawl_all_companies(
    companies_csv_path: str = COMPANIES_CSV,
    filter_ai_only: bool = True,
    filter_priority: list = ["High", "Medium"],
    max_companies: int = 50,
    max_workers: int = 8
) -> list:
    if not os.path.exists(companies_csv_path):
        print(f"Error: CSV not found at {companies_csv_path}")
        return []
        
    df = pd.read_csv(companies_csv_path)
    if filter_ai_only:
        df = df[df["ai_hiring"] == "Yes"]
    if filter_priority:
        df = df[df["priority"].isin(filter_priority)]
    
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    df["_sort"] = df["priority"].map(priority_order)
    df = df.sort_values("_sort").head(max_companies)
    
    companies = df.to_dict("records")
    print(f"\nCrawling {len(companies)} company career pages...")
    
    all_jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        future_map = {ex.submit(crawl_career_page, company): company["company"] for company in companies}
        for future in concurrent.futures.as_completed(future_map):
            try:
                jobs = future.result(timeout=45)
                all_jobs.extend(jobs)
            except Exception as e:
                print(f"  FAILED [{future_map[future]}] {str(e)[:50]}")
    
    print(f"\nCrawl complete! Jobs found: {len(all_jobs)}")
    return all_jobs

def keyword_filter_jobs(jobs: list, profile: dict) -> list:
    target_roles = profile.get("job_preferences", {}).get("target_roles", [])
    skills = []
    for skill_list in profile.get("skills", {}).values():
        skills.extend(skill_list)
    
    all_keywords = set()
    for kw in target_roles + skills:
        all_keywords.add(kw.lower())
        for word in kw.lower().split():
            if len(word) > 3: all_keywords.add(word)
    
    always_include = {"ai", "ml", "data", "python", "analyst", "engineer", "machine learning", "artificial intelligence", "nlp", "llm", "generative", "cloud", "analytics", "scientist", "research", "deep learning", "neural", "automation", "geospatial", "gis", "remote sensing", "satellite", "quant", "quantitative", "finance", "trading"}
    all_keywords |= always_include
    
    filtered = []
    for job in jobs:
        searchable = f"{job.get('title','')} {job.get('department','')} {job.get('description_snippet','')} ".lower()
        if any(kw in searchable for kw in all_keywords):
            filtered.append(job)
    
    print(f"Keyword filter: {len(jobs)} → {len(filtered)} relevant jobs")
    return filtered

def search_jobs_from_companies(
    profile: dict,
    companies_csv: str = COMPANIES_CSV,
    max_companies: int = 50,
    days_old: int = 30
) -> list:
    all_jobs = crawl_all_companies(
        companies_csv_path=companies_csv,
        filter_ai_only=True,
        filter_priority=["High", "Medium"],
        max_companies=max_companies,
        max_workers=8
    )
    all_jobs = [j for j in all_jobs if j.get("days_old", 99) <= days_old]
    relevant_jobs = keyword_filter_jobs(all_jobs, profile)
    return relevant_jobs
