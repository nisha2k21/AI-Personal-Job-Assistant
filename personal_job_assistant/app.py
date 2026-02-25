import streamlit as st
import os
import json
from datetime import datetime
from dotenv import load_dotenv
import pandas as pd
from config import COMPANIES_CSV, PROFILE_JSON, DATABASE_PATH
from src.database.db import init_db, get_all_jobs, update_application_status
from src.profile.profile_manager import load_profile, save_profile
from src.agent.graph import build_job_search_agent
from src.dashboard.motivator import get_daily_motivation

# Page config
st.set_page_config(
    page_title="Personal AI Job Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for premium look
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .stButton>button {
        border-radius: 8px;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }
    .card {
        padding: 20px;
        border-radius: 12px;
        background: white;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        margin-bottom: 20px;
    }
    .badge {
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .badge-apply-now { background-color: #d1fae5; color: #065f46; border: 1px solid #34d399; }
    .badge-apply { background-color: #dbeafe; color: #1e40af; border: 1px solid #60a5fa; }
    .badge-consider { background-color: #f3f4f6; color: #374151; border: 1px solid #d1d5db; }
    </style>
    """, unsafe_allow_html=True)

# Initialize DB
init_db()

# Sidebar Navigation
with st.sidebar:
    st.title("🚀 Job Assistant")
    st.write(f"Hello, **Nisha Kumari**!")
    
    page = st.radio(
        "Navigation",
        ["👤 My Profile", "🔍 Job Search", "🏢 Company Database", "👤 HR Contacts & Referrals", 
         "📊 Application Tracker", "🌟 Daily Motivation", "🤖 AI Career Coach", "⚙️ Settings"]
    )
    
    st.divider()
    if st.button("🔄 Refresh Data"):
        st.rerun()

# --- Page Routing ---

if page == "👤 My Profile":
    st.header("👤 My Profile")
    profile = load_profile()
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("Personal Info")
        name = st.text_input("Full Name", profile['personal']['name'])
        email = st.text_input("Email", profile['personal']['email'])
        location = st.text_input("Location", profile['personal']['location'])
        
    with col2:
        st.subheader("Job Preferences")
        min_salary = st.number_input("Min Salary (LPA)", value=profile['job_preferences']['min_salary_lpa'])
        max_salary = st.number_input("Max Salary (LPA)", value=profile['job_preferences']['max_salary_lpa'])
        
    st.subheader("Skills")
    # Display skills as badges
    for category, skills in profile['skills'].items():
        st.write(f"**{category.replace('_', ' ').title()}:**")
        st.write(" ".join([f"`{s}`" for s in skills]))

    if st.button("Save Profile"):
        profile['personal']['name'] = name
        profile['personal']['email'] = email
        profile['personal']['location'] = location
        profile['job_preferences']['min_salary_lpa'] = min_salary
        profile['job_preferences']['max_salary_lpa'] = max_salary
        save_profile(profile)
        st.success("Profile updated!")

elif page == "🔍 Job Search":
    st.header("🔍 Job Search")
    profile = load_profile()
    
    col1, col2 = st.columns([2, 1])
    with col1:
        keywords = st.multiselect("Search Keywords", profile['search_keywords'], default=profile['search_keywords'])
    with col2:
        max_age = st.selectbox("Max Job Age", ["7 days", "14 days", "30 days"], index=2)

    if st.button("🚀 Run AI Job Search", use_container_width=True):
        with st.status("🤖 Running AI Job Search Agent...", expanded=True) as status:
            agent = build_job_search_agent()
            initial_state = {
                "profile": profile,
                "search_keywords": keywords,
                "current_keyword_index": 0,
                "total_keywords": len(keywords),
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
                "messages": []
            }
            
            st.write("Crawling company career pages...")
            final_state = agent.invoke(initial_state)
            status.update(label="Search complete!", state="complete")
            
        st.balloons()
        st.subheader("Briefing from Gemini")
        if final_state.get('messages'):
            st.info(final_state['messages'][-1])
        else:
            st.info("No briefing generated.")

    # Display results from DB
    st.divider()
    st.subheader("Recommended for You")
    jobs = get_all_jobs()
    jobs = sorted(jobs, key=lambda x: x.get('match_score', 0) if x.get('match_score') else 0, reverse=True)
    
    for job in jobs[:20]:
        with st.container():
            score = job.get('match_score', 0)
            badge_class = "badge-apply-now" if score >= 80 else "badge-apply" if score >= 60 else "badge-consider"
            rec = job.get('recommendation', 'CONSIDER')
            
            st.markdown(f"""
            <div class="card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="badge {badge_class}">{rec} • Match: {score}/100</span>
                    <span style="color:#666; font-size:0.9rem;">{job.get('source_platform', 'direct')}</span>
                </div>
                <h3 style="margin-bottom:0;">{job.get('title')}</h3>
                <p style="color:#007bff; margin-top:0;">{job.get('company')} • {job.get('location')}</p>
                <p><i>"{job.get('one_line_reason')}"</i></p>
                <div style="display:flex; gap:10px;">
                    <a href="{job.get('job_url')}" target="_blank"><button style="padding:5px 15px; border-radius:5px; background:#007bff; color:white; border:none; cursor:pointer;">Apply Now</button></a>
                    <button onclick="window.location.reload()" style="padding:5px 15px; border-radius:5px; background:#28a745; color:white; border:none; cursor:pointer;">Track Job</button>
                </div>
            </div>
            """, unsafe_allow_html=True)

elif page == "🏢 Company Database":
    st.header("🏢 Company Database")
    if not os.path.exists(COMPANIES_CSV):
        st.error(f"Company database CSV not found at {COMPANIES_CSV}")
    else:
        df = pd.read_csv(COMPANIES_CSV)
        st.write(f"Total Companies: **{len(df)}**")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            sector_filter = st.multiselect("Sector", options=df['sector'].unique())
        with col2:
            priority_filter = st.multiselect("Priority", options=df['priority'].unique())
        with col3:
            search_query = st.text_input("Search Company", "")
            
        filtered_df = df.copy()
        if sector_filter:
            filtered_df = filtered_df[filtered_df['sector'].isin(sector_filter)]
        if priority_filter:
            filtered_df = filtered_df[filtered_df['priority'].isin(priority_filter)]
        if search_query:
            filtered_df = filtered_df[filtered_df['company'].str.contains(search_query, case=False)]
            
        st.dataframe(filtered_df, use_container_width=True)
        
        st.divider()
        st.subheader("Add New Company")
        with st.form("add_company"):
            c1, c2, c3 = st.columns(3)
            with c1:
                new_name = st.text_input("Company Name")
                new_sector = st.text_input("Sector")
                new_hq = st.text_input("HQ City")
            with c2:
                new_type = st.text_input("Type")
                new_size = st.text_input("Size")
                new_web = st.text_input("Website URL")
            with c3:
                new_career = st.text_input("Career Page URL")
                new_ai = st.selectbox("AI Hiring", ["Yes", "No"])
                new_priority = st.selectbox("Priority", ["High", "Medium", "Low"])
                
            if st.form_submit_button("Add Company"):
                new_row = {
                    "company": new_name, "sector": new_sector, "hq": new_hq,
                    "type": new_type, "size": new_size, "website": new_web,
                    "career_page": new_career, "ai_hiring": new_ai, "priority": new_priority
                }
                df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
                df.to_csv(COMPANIES_CSV, index=False)
                st.success(f"Added {new_name} to database!")
                st.rerun()

elif page == "📊 Application Tracker":
    st.header("📊 Application Tracker")
    jobs = get_all_jobs()
    applied_jobs = [j for j in jobs if j['application_status'] != 'not_applied']
    
    if not applied_jobs:
        st.info("No applications tracked yet. Go to 'Job Search' to find and track some!")
    else:
        df = pd.DataFrame(applied_jobs)
        st.dataframe(df[['title', 'company', 'location', 'application_status', 'match_score']])

elif page == "🌟 Daily Motivation":
    st.header("🌟 Daily Motivation")
    profile = load_profile()
    quote = get_daily_motivation(profile['experience_summary'])
    
    st.markdown(f"""
    <div style="padding:40px; text-align:center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color:white; border-radius:15px; box-shadow:0 10px 25px rgba(0,0,0,0.1);">
        <h1 style="font-size:3rem; margin-bottom:20px;">"{quote}"</h1>
        <p style="font-size:1.2rem; opacity:0.8;">Generated just for you, Nisha.</p>
    </div>
    """, unsafe_allow_html=True)

elif page == "🤖 AI Career Coach":
    st.header("🤖 AI Career Coach")
    profile = load_profile()
    
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask your career coach..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            # Placeholder for Gemini call
            model = genai.GenerativeModel('gemini-1.5-flash')
            response = model.generate_content(f"User Profile: {profile}\nUser Prompt: {prompt}\nBe a supportive career coach.")
            st.markdown(response.text)
            st.session_state.messages.append({"role": "assistant", "content": response.text})

elif page == "⚙️ Settings":
    st.header("⚙️ Settings")
    st.write("Configure your assistant here.")
    st.toggle("Auto-refresh jobs daily at 9:00 AM", value=True)
    if st.button("🗑️ Reset All Data", type="primary"):
        if os.path.exists(DATABASE_PATH):
            os.remove(DATABASE_PATH)
        st.success("Database reset!")

# Footer
st.markdown("---")
st.caption("Personal AI Job Assistant • Built by Nisha Kumari with ❤️ and Gen AI")
