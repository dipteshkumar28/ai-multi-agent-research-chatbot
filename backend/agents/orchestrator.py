from typing import AsyncGenerator, TypedDict, List, Optional, Annotated
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from models.state import ResearchState
from workflow.graph import build_research_graph
from dotenv import load_dotenv

load_dotenv() 



AGENT_META = {
    "planner": {
        "label": "Planner Agent",
        "icon": "🗺️",
        "description": "Creating research plan..."
    },
    "search": {
        "label": "Search Agent",
        "icon": "🔍",
        "description": "Gathering information..."
    },
    "writer": {
        "label": "Writer Agent",
        "icon": "✍️",
        "description": "Generating report..."
    },
    "reviewer": {
        "label": "Reviewer Agent",
        "icon": "✅",
        "description": "Fact-checking output..."
    }
}

class ResearchOrchestrator:
    def __init__(self):
        self.graph = build_research_graph()
        self._final_report = None

    async def run(self, query: str) -> AsyncGenerator[dict, None]:
        initial_state: ResearchState = {
            "query": query,
            "plan": None,
            "search_results": [],
            "draft_report": None,
            "final_report": None,
            "review_notes": None,
            "current_agent": "planner",
            "error": None
        }

        agents_order = ["planner", "search", "writer", "reviewer"]
        
        # Stream agent-by-agent updates
        async for chunk in self.graph.astream(initial_state):
            for node_name, node_state in chunk.items():
                if node_name in AGENT_META:
                    meta = AGENT_META[node_name]
                    
                    # Agent started
                    yield {
                        "type": "agent_start",
                        "agent": node_name,
                        "label": meta["label"],
                        "icon": meta["icon"],
                        "description": meta["description"],
                        "step": agents_order.index(node_name) + 1,
                        "total": len(agents_order)
                    }
                    
                    # Agent output
                    output = ""
                    if node_name == "planner":
                        output = node_state.get("plan", "")
                    elif node_name == "search":
                        results = node_state.get("search_results", [])
                        output = results[-1] if results else ""
                    elif node_name == "writer":
                        output = node_state.get("draft_report", "")
                    elif node_name == "reviewer":
                        output = node_state.get("final_report", "")
                        review_notes = node_state.get("review_notes", "")
                        self._final_report = output
                        
                        yield {
                            "type": "agent_done",
                            "agent": node_name,
                            "label": meta["label"],
                            "output": output,
                            "review_notes": review_notes,
                            "is_final": True
                        }
                        continue
                    
                    yield {
                        "type": "agent_done",
                        "agent": node_name,
                        "label": meta["label"],
                        "output": output,
                        "is_final": False
                    }

    def get_final_report(self) -> Optional[str]:
        return self._final_report
