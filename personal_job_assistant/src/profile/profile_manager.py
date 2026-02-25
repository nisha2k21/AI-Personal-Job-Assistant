import json
import os
from config import PROFILE_JSON

PROFILE_PATH = PROFILE_JSON

def load_profile():
    if not os.path.exists(PROFILE_PATH):
        return {}
    with open(PROFILE_PATH, 'r') as f:
        return json.load(f)

def save_profile(profile_data):
    with open(PROFILE_PATH, 'w') as f:
        json.dump(profile_data, f, indent=2)

def update_search_keywords(keywords):
    profile = load_profile()
    profile['search_keywords'] = keywords
    save_profile(profile)

def update_job_preferences(preferences):
    profile = load_profile()
    profile['job_preferences'] = preferences
    save_profile(profile)
