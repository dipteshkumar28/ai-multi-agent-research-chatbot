from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv               
from models.state import ResearchState
import os

load_dotenv()




def get_llm(temperature: float = 0.3):
    return ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
        google_api_key=os.getenv("GEMINI_API_KEY"),
        temperature=temperature,
    )

# ── Agent Nodes ──────────────────────────────────────────────────────────────

async def planner_agent(state: ResearchState) -> dict:
    """Creates a structured research plan."""
    llm = get_llm(temperature=0.2)
    try:
        response = llm.invoke([
        SystemMessage(content="""You are a senior research planner. 
        Create a clear, structured research plan with 3-5 specific search queries.
        Format: numbered list of search angles to investigate."""),
        HumanMessage(content=f"Research topic: {state['query']}")
        ])

        return {
           "plan": response.content, 
           "current_agent": "planner"
        }
    except Exception as e:
        return {"error": str(e), "current_agent": "planner"}


async def search_agent(state: ResearchState) -> dict:
    """Simulates gathering information based on the research plan."""
    llm = get_llm(temperature=0.5)
    
    # In production: integrate real search APIs (SerpAPI, Tavily, etc.)
    try:
        response = llm.invoke([
        SystemMessage(content="""You are a research analyst. 
        Based on the research plan, synthesize comprehensive information.
        Include: key facts, statistics, recent developments, expert perspectives.
        Structure your findings clearly."""),
        HumanMessage(content=f"""
             Research Query: {state['query']}
             Research Plan: {state['plan']}

             Gather and synthesize detailed information for each research angle in the plan.
        """)
         ])
    
        return {
        "search_results": [response.content],
        "current_agent": "search"
         }
    except Exception as e:
        return {"error": str(e), "current_agent": "search"}


async def writer_agent(state: ResearchState) -> dict:
    """Generates a comprehensive research report."""
    llm = get_llm(temperature=0.4)
    
    search_data = "\n\n".join(state["search_results"])
    
    try:
        response = llm.invoke([
        SystemMessage(content="""You are an expert research writer.
        Write a comprehensive, well-structured research report in Markdown.
        Include: Executive Summary, Key Findings, Detailed Analysis, Conclusion.
        Use headers, bullet points, and clear sections. Be thorough and informative."""),
        HumanMessage(content=f"""
           Topic: {state['query']}
           Research Plan: {state['plan']}
           Research Data: {search_data}

           Write a complete research report.
        """)
        ])
    
        return {
        "draft_report": response.content,
        "current_agent": "writer"
    }
    except Exception as e:
        return {"error": str(e), "current_agent": "writer"}

async def reviewer_agent(state: ResearchState) -> dict:
    """Fact-checks and improves the draft report."""
    llm = get_llm(temperature=0.2)
    
    try:
        response = llm.invoke([
        SystemMessage(content="""You are a critical fact-checker and editor.
        Review the research report for:
        - Accuracy and consistency
        - Logical flow and completeness  
        - Missing important aspects
        - Clarity and professionalism
        
        Output the IMPROVED final report in Markdown, incorporating all fixes.
        Add a brief "Review Notes" section at the end noting what was verified/improved."""),
        HumanMessage(content=f"""
          Original Query: {state['query']}
          Draft Report:
          {state['draft_report']}

          Provide the final, fact-checked, improved report.
          """)
         ])
    
        content = response.content
    
       # Split review notes from report
        review_marker = "## Review Notes"
        if review_marker in content:
           parts = content.split(review_marker, 1)
           final_report = parts[0].strip()
           review_notes = review_marker + parts[1]
        else:
           final_report = content
           review_notes = "Report reviewed and approved."
    
        return {
           "final_report": final_report,
           "review_notes": review_notes,
           "current_agent": "reviewer"
        }
    except Exception as e:
        return {"error": str(e), "current_agent": "reviewer"}

