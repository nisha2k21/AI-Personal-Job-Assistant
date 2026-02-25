from langgraph.graph import StateGraph, END
from src.agent.state import JobSearchAgentState
from src.agent.nodes import (
    job_scraper_node, 
    deduplicator_node, 
    relevance_scorer_node, 
    contact_finder_node, 
    database_save_node, 
    summary_reporter_node
)

def build_job_search_agent():
    graph = StateGraph(JobSearchAgentState)
    
    graph.add_node("scraper", job_scraper_node)
    graph.add_node("dedup", deduplicator_node)
    graph.add_node("scorer", relevance_scorer_node)
    graph.add_node("contacts", contact_finder_node)
    graph.add_node("db_save", database_save_node)
    graph.add_node("reporter", summary_reporter_node)
    
    graph.set_entry_point("scraper")
    
    # After scraping one keyword, check if more keywords remain
    def more_keywords(state) -> str:
        idx = state['current_keyword_index']
        total = state['total_keywords']
        if idx < total:
            return "scraper"    # loop: scrape next keyword
        return "dedup"          # all keywords done: proceed
    
    graph.add_conditional_edges(
        "scraper",
        more_keywords,
        {"scraper": "scraper", "dedup": "dedup"}
    )
    
    graph.add_edge("dedup", "scorer")
    graph.add_edge("scorer", "contacts")
    graph.add_edge("contacts", "db_save")
    graph.add_edge("db_save", "reporter")
    graph.add_edge("reporter", END)
    
    return graph.compile()
