from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv
from models.state import ResearchState
from discipline.challenger import format_challenges_markdown
import os

load_dotenv()


def get_llm(temperature: float = 0.3):
    return ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
        google_api_key=os.getenv("GEMINI_API_KEY"),
        temperature=temperature,
    )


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
    except Exception as exc:
        return {"error": str(exc), "current_agent": "planner"}


async def search_agent(state: ResearchState) -> dict:
    """Synthesizes research based on the current plan."""
    llm = get_llm(temperature=0.5)
    try:
        response = llm.invoke([
            SystemMessage(content="""You are a research analyst.
            Based on the research plan, synthesize comprehensive information.
            Include key facts, statistics, developments, and expert perspectives.
            Be explicit about uncertainty and do not invent citations or claim
            to have searched external sources when no search tool was used."""),
            HumanMessage(content=f"""
                Research Query: {state['query']}
                Research Plan: {state['plan']}

                Gather and synthesize detailed information for each research angle.
            """)
        ])

        return {
            "search_results": [response.content],
            "current_agent": "search"
        }
    except Exception as exc:
        return {"error": str(exc), "current_agent": "search"}


async def writer_agent(state: ResearchState) -> dict:
    """Generates a comprehensive research report."""
    llm = get_llm(temperature=0.4)
    search_data = "\n\n".join(state["search_results"])

    try:
        response = llm.invoke([
            SystemMessage(content="""You are an expert research writer.
            Write a comprehensive, well-structured research report in Markdown.
            Include: Executive Summary, Key Findings, Detailed Analysis, Conclusion.
            Use headers, bullet points, and clear sections. Be thorough and informative.
            Distinguish supplied research notes from independently verified facts."""),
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
    except Exception as exc:
        return {"error": str(exc), "current_agent": "writer"}


async def reviewer_agent(state: ResearchState) -> dict:
    """Reviews the report and preserves structured research challenges."""
    llm = get_llm(temperature=0.2)
    challenges = state.get("research_challenges", [])
    challenge_context = "\n".join(
        f"- {item.get('title')}: {item.get('question')} "
        f"(severity: {item.get('severity')}; evidence: {item.get('evidence')})"
        for item in challenges
    )

    try:
        response = await llm.ainvoke([
            SystemMessage(content="""You are a critical research editor.
            Review the draft for internal consistency, logical gaps, missing
            assumptions, and clarity. You cannot independently verify facts
            unless supporting source material is supplied. Do not describe
            automated challenge prompts as proven errors. Do not remove or
            resolve research challenges; they will be appended separately.
            Output the improved report in Markdown and add a brief
            'Review Notes' section describing editorial changes and limitations."""),
            HumanMessage(content=f"""
                Original Query:
                {state['query']}

                Draft Report:
                {state.get('draft_report') or ''}

                Automated Research Challenges (review prompts, not proven errors):
                {challenge_context or 'No challenges were raised.'}

                Relevant Researcher Memory:
                {state.get('memory_context') or 'No researcher memories were retrieved.'}

                Improve the report without claiming external fact verification.
            """)
        ])

        content = response.content
        review_marker = "## Review Notes"
        if review_marker in content:
            parts = content.split(review_marker, 1)
            final_report = parts[0].strip()
            review_notes = review_marker + parts[1]
        else:
            final_report = content.strip()
            review_notes = "Report reviewed for clarity and internal consistency."

        challenge_markdown = format_challenges_markdown(challenges)
        if challenge_markdown:
            final_report = f"{final_report.rstrip()}\n\n{challenge_markdown}"
            review_notes += (
                "\n\nAutomated research challenges are included for human review; "
                "they are not proof of a methodological error."
            )

        return {
            "final_report": final_report,
            "review_notes": review_notes,
            "current_agent": "reviewer"
        }
    except Exception as exc:
        return {"error": str(exc), "current_agent": "reviewer"}
