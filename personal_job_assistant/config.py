# config.py — Central config for all file paths
import os

# Base directory of the project
BASE_DIR = r"D:\AI JOB\personal_job_assistant"

# File paths
COMPANIES_CSV  = os.path.join(BASE_DIR, "india_companies_database.csv")
PROFILE_JSON   = os.path.join(BASE_DIR, "data", "nisha_profile.json")
DATABASE_PATH  = os.path.join(BASE_DIR, "data", "job_assistant.db")
RESUME_PATH    = os.path.join(BASE_DIR, "data", "resume.pdf")
OUTPUTS_DIR    = os.path.join(BASE_DIR, "outputs")

# Ensure directories exist
os.makedirs(os.path.dirname(PROFILE_JSON), exist_ok=True)
os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)
