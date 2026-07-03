from typing import TypedDict, List, Optional, Annotated
import operator
 

class ResearchState(TypedDict):
    query: str
    plan: Optional[str]
    search_results: Annotated[List[str], operator.add]
    draft_report: Optional[str]
    final_report: Optional[str]
    review_notes: Optional[str]
    current_agent: str
    error: Optional[str]