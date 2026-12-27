import json
from typing import AsyncGenerator, Optional

from dotenv import load_dotenv

from memory.service import retrieve_relevant_memories
from models.state import ResearchState
from workflow.graph import build_research_graph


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
    "challenger": {
        "label": "Research Challenger",
        "icon": "⚖️",
        "description": "Checking research assumptions and historical memory..."
    },
    "reviewer": {
        "label": "Reviewer Agent",
        "icon": "✅",
        "description": "Reviewing report and research challenges..."
    }
}


class ResearchOrchestrator:
    def __init__(self):
        self.graph = build_research_graph()
        self._final_report = None
        self._research_challenges = []

    async def run(
        self,
        query: str,
        researcher_id: Optional[str] = None
    ) -> AsyncGenerator[dict, None]:
        """
        Run the research graph and optionally preload researcher memories.

        Research memories are retrieved before graph execution. The challenger
        node then combines relevant memories with deterministic discipline
        playbooks and sends the resulting questions to the reviewer.
        """
        memories = []
        if researcher_id:
            memories = await retrieve_relevant_memories(
                researcher_id=researcher_id,
                query=query,
                top_k=5,
            )

        memory_context = "\n\n".join(
            (
                f"Memory type: {memory.get('memory_type')}\n"
                f"Topic: {memory.get('topic')}\n"
                f"Content: {memory.get('content')}\n"
                f"Reasoning: {memory.get('reasoning', '')}\n"
                f"Source: {memory.get('source', '')}\n"
                f"Matched terms: {', '.join(memory.get('matched_terms', []))}"
            )
            for memory in memories
        )

        initial_state: ResearchState = {
            "query": query,
            "plan": None,
            "search_results": [],
            "draft_report": None,
            "final_report": None,
            "review_notes": None,
            "current_agent": "planner",
            "error": None,
            "researcher_id": researcher_id,
            "retrieved_memories": memories,
            "memory_context": memory_context,
            "research_challenges": [],
        }

        agents_order = ["planner", "search", "writer", "challenger", "reviewer"]

        async for chunk in self.graph.astream(initial_state):
            for node_name, node_state in chunk.items():
                if node_name not in AGENT_META:
                    continue

                meta = AGENT_META[node_name]
                yield {
                    "type": "agent_start",
                    "agent": node_name,
                    "label": meta["label"],
                    "icon": meta["icon"],
                    "description": meta["description"],
                    "step": agents_order.index(node_name) + 1,
                    "total": len(agents_order)
                }

                output = ""
                if node_name == "planner":
                    output = node_state.get("plan", "")
                elif node_name == "search":
                    results = node_state.get("search_results", [])
                    output = results[-1] if results else ""
                elif node_name == "writer":
                    output = node_state.get("draft_report", "")
                elif node_name == "challenger":
                    challenges = node_state.get("research_challenges", [])
                    self._research_challenges = challenges
                    output = json.dumps(
                        challenges,
                        ensure_ascii=False,
                        indent=2,
                        default=str,
                    )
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
                        "research_challenges": self._research_challenges,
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

    def get_research_challenges(self) -> list[dict]:
        return self._research_challenges
