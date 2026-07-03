from models.state import ResearchState
from langgraph.graph import StateGraph, END
from agents.agents import planner_agent, search_agent, writer_agent, reviewer_agent
from models.state import ResearchState


def build_research_graph():
    graph = StateGraph(ResearchState)
    
    graph.add_node("planner", planner_agent)
    graph.add_node("search", search_agent)
    graph.add_node("writer", writer_agent)
    graph.add_node("reviewer", reviewer_agent)
    
    graph.set_entry_point("planner")
    graph.add_edge("planner", "search")
    graph.add_edge("search", "writer")
    graph.add_edge("writer", "reviewer")
    graph.add_edge("reviewer", END)
    
    return graph.compile()
