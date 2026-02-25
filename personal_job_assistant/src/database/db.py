import sqlite3
import json
import os
from datetime import datetime
from config import DATABASE_PATH

DB_PATH = DATABASE_PATH

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Jobs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        job_id TEXT PRIMARY KEY,
        title TEXT,
        company TEXT,
        company_url TEXT,
        location TEXT,
        job_url TEXT,
        description TEXT,
        salary_min REAL,
        salary_max REAL,
        salary_currency TEXT,
        job_type TEXT,
        date_posted TEXT,
        source_platform TEXT,
        search_keyword TEXT,
        match_score INTEGER,
        matching_skills TEXT, -- JSON string
        missing_skills TEXT, -- JSON string
        recommendation TEXT,
        one_line_reason TEXT,
        hr_name TEXT,
        hr_email TEXT,
        hr_linkedin TEXT,
        hr_title TEXT,
        contact_confidence TEXT,
        scraped_at TEXT,
        is_new INTEGER DEFAULT 1,
        application_status TEXT DEFAULT 'not_applied'
    )
    """)
    
    # Applications Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS applications (
        application_id TEXT PRIMARY KEY,
        job_id TEXT,
        applied_at TEXT,
        application_method TEXT,
        cover_letter_used INTEGER,
        referral_asked INTEGER,
        referral_from TEXT,
        current_status TEXT,
        last_status_update TEXT,
        notes TEXT,
        company_url TEXT,
        hr_contacted INTEGER,
        FOREIGN KEY (job_id) REFERENCES jobs (job_id)
    )
    """)
    
    # Contacts Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        contact_id TEXT PRIMARY KEY,
        company TEXT,
        hr_name TEXT,
        hr_email TEXT,
        hr_linkedin TEXT,
        hr_title TEXT,
        found_via TEXT,
        confidence TEXT,
        contacted_at TEXT,
        response_received INTEGER DEFAULT 0,
        notes TEXT
    )
    """)
    
    conn.commit()
    conn.close()

def save_job(job_data):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if job exists
    cursor.execute("SELECT job_id FROM jobs WHERE job_id = ?", (job_data['job_id'],))
    if cursor.fetchone():
        # Update existing job if needed, but for now we might just skip or update match score
        cursor.execute("""
        UPDATE jobs SET 
            match_score = ?, matching_skills = ?, missing_skills = ?, 
            recommendation = ?, one_line_reason = ?, hr_name = ?, 
            hr_email = ?, hr_linkedin = ?, hr_title = ?, contact_confidence = ?
        WHERE job_id = ?
        """, (
            job_data.get('match_score'), json.dumps(job_data.get('matching_skills', [])),
            json.dumps(job_data.get('missing_skills', [])), job_data.get('recommendation'),
            job_data.get('one_line_reason'), job_data.get('hr_name'),
            job_data.get('hr_email'), job_data.get('hr_linkedin'),
            job_data.get('hr_title'), job_data.get('contact_confidence'),
            job_data['job_id']
        ))
    else:
        cursor.execute("""
        INSERT INTO jobs (
            job_id, title, company, company_url, location, job_url, description,
            salary_min, salary_max, salary_currency, job_type, date_posted,
            source_platform, search_keyword, match_score, matching_skills,
            missing_skills, recommendation, one_line_reason, hr_name, hr_email,
            hr_linkedin, hr_title, contact_confidence, scraped_at, is_new
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_data['job_id'], job_data.get('title'), job_data.get('company'),
            job_data.get('company_url'), job_data.get('location'), job_data.get('job_url'),
            job_data.get('description'), job_data.get('salary_min'), job_data.get('salary_max'),
            job_data.get('salary_currency'), job_data.get('job_type'), job_data.get('date_posted'),
            job_data.get('source_platform'), job_data.get('search_keyword'),
            job_data.get('match_score'), json.dumps(job_data.get('matching_skills', [])),
            json.dumps(job_data.get('missing_skills', [])), job_data.get('recommendation'),
            job_data.get('one_line_reason'), job_data.get('hr_name'), job_data.get('hr_email'),
            job_data.get('hr_linkedin'), job_data.get('hr_title'), job_data.get('contact_confidence'),
            job_data.get('scraped_at'), 1
        ))
    
    conn.commit()
    conn.close()

def get_all_jobs(filter_status=None):
    conn = get_db_connection()
    query = "SELECT * FROM jobs"
    if filter_status:
        query += " WHERE application_status = ?"
        rows = conn.execute(query, (filter_status,)).fetchall()
    else:
        rows = conn.execute(query).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_application_status(job_id, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE jobs SET application_status = ?, is_new = 0 WHERE job_id = ?", (status, job_id))
    
    # Also update application table if it exists
    cursor.execute("SELECT application_id FROM applications WHERE job_id = ?", (job_id,))
    if not cursor.fetchone():
        app_id = f"app_{job_id}"
        cursor.execute("""
        INSERT INTO applications (application_id, job_id, applied_at, current_status, last_status_update)
        VALUES (?, ?, ?, ?, ?)
        """, (app_id, job_id, datetime.now().isoformat(), status, datetime.now().isoformat()))
    else:
        cursor.execute("""
        UPDATE applications SET current_status = ?, last_status_update = ?
        WHERE job_id = ?
        """, (status, datetime.now().isoformat(), job_id))
        
    conn.commit()
    conn.close()

def save_contact(contact_data):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT OR REPLACE INTO contacts (
        contact_id, company, hr_name, hr_email, hr_linkedin, hr_title,
        found_via, confidence, contacted_at, notes
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        contact_data['contact_id'], contact_data.get('company'),
        contact_data.get('hr_name'), contact_data.get('hr_email'),
        contact_data.get('hr_linkedin'), contact_data.get('hr_title'),
        contact_data.get('found_via'), contact_data.get('confidence'),
        contact_data.get('contacted_at'), contact_data.get('notes')
    ))
    conn.commit()
    conn.close()
