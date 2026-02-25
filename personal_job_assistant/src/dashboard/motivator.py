import os
import google.generativeai as genai
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

def get_daily_motivation(profile_summary):
    model = genai.GenerativeModel('gemini-1.5-flash')
    prompt = f"""
Write one powerful, specific motivational quote for Nisha Kumari.
Background: {profile_summary}
Make it feel written for HER, specifically mentioning her EEE background, Google Scholar badge, or LiDAR experience.
Max 40 words. No clichés.
"""
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except:
        return "You are built for great things. Keep pushing, Nisha!"

def get_success_story():
    model = genai.GenerativeModel('gemini-1.5-flash')
    prompt = "Write a 3-sentence success story about a fictional person similar to Nisha (EEE background, AI pivot) who landed their dream Gen AI job. Make it inspiring and realistic."
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except:
        return "Someone with your background just landed a lead AI role. Your turn is next!"
