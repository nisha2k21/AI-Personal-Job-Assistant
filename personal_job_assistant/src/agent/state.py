from typing import TypedDict, Annotated, List, Dict, Any
import operator

class JobSearchAgentState(TypedDict):
    # Input
    profile: Dict[str, Any]               # full nisha_profile.json
    search_keywords: List[str]            # keywords to search
    
    # Search results (filled by nodes)
    raw_jobs: List[Dict[str, Any]]         # all scraped jobs (unfiltered)
    filtered_jobs: List[Dict[str, Any]]    # after match scoring
    deduplicated_jobs: List[Dict[str, Any]] # after dedup
    enriched_jobs: List[Dict[str, Any]]     # after HR contact lookup
    
    # Agent control
    current_keyword_index: int             # which keyword we're on
    total_keywords: int
    search_complete: bool
    contacts_found: int
    
    # Summary
    total_jobs_found: int
    new_jobs_since_last_run: int
    top_matches: List[Dict[str, Any]]      # top 10 highest scored jobs
    agent_log: List[str]                   # log of each step (for UI display)
    messages: Annotated[List[Any], operator.add]
