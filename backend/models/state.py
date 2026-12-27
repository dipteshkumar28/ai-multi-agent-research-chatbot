from typing import Annotated, NotRequired, TypedDict
import operator


class ResearchState(TypedDict):
    query: str
    plan: str | None
    search_results: Annotated[list[str], operator.add]
    draft_report: str | None
    final_report: str | None
    review_notes: str | None
    current_agent: str
    error: str | None

    # Optional additions keep existing graph callers backward-compatible.
    researcher_id: NotRequired[str | None]
    retrieved_memories: NotRequired[list[dict]]
    memory_context: NotRequired[str]
    research_challenges: NotRequired[list[dict]]
