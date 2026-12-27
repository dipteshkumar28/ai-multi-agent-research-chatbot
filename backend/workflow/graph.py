from langgraph.graph import END, StateGraph

from agents.agents import (
    planner_agent,
    reviewer_agent,
    search_agent,
    writer_agent,
)
from discipline.challenger import research_challenger_agent
from models.state import ResearchState


def build_research_graph():
    graph = StateGraph(ResearchState)

    graph.add_node("planner", planner_agent)
    graph.add_node("search", search_agent)
    graph.add_node("writer", writer_agent)
    graph.add_node("challenger", research_challenger_agent)
    graph.add_node("reviewer", reviewer_agent)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "search")
    graph.add_edge("search", "writer")
    graph.add_edge("writer", "challenger")
    graph.add_edge("challenger", "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()
