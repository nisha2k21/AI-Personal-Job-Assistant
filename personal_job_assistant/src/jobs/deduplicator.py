def deduplicate_jobs(jobs, existing_ids=None):
    if existing_ids is None:
        existing_ids = set()
    
    seen_fingerprints = {}
    for job in jobs:
        if job['job_id'] in existing_ids:
            continue
            
        company = str(job.get('company', '')).lower()
        title = str(job.get('title', '')).lower()
        location = str(job.get('location', '')).lower()
        fingerprint = f"{company}_{title}_{location}"
        
        if fingerprint in seen_fingerprints:
            existing_job = seen_fingerprints[fingerprint]
            if len([v for v in job.values() if v]) > len([v for v in existing_job.values() if v]):
                seen_fingerprints[fingerprint] = job
        else:
            seen_fingerprints[fingerprint] = job
            
    return list(seen_fingerprints.values())
