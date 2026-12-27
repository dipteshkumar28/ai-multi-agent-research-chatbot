import re
from typing import Any


_FINANCE_TERMS = re.compile(
    r"\b(finance|financial|trading|trader|backtest(?:ing)?|quant(?:itative)?|"
    r"portfolio|equity|stock|shares|returns|sharpe|alpha|investment|market)\b",
    re.IGNORECASE,
)
_BACKTEST_TERMS = re.compile(
    r"\b(backtest(?:ing)?|historical test|out[- ]of[- ]sample|"
    r"strategy performance|trading strategy|parameter optimization)\b",
    re.IGNORECASE,
)
_LOOKAHEAD_RISK_TERMS = re.compile(
    r"\b(look[- ]?ahead(?: bias)?|future (?:data|information|leakage)|"
    r"point[- ]in[- ]time|restated (?:data|financials)|revised (?:data|financials)|"
    r"current (?:index )?constituents|survivorship bias)\b",
    re.IGNORECASE,
)
_MULTIPLE_TESTING_TERMS = re.compile(
    r"\b(multiple testing|multiple comparisons|false discovery|"
    r"deflated sharpe|bonferroni|number of trials|"
    r"parameter (?:search|sweep|optimization)|"
    r"optim(?:ized|isation|ization) parameters|"
    r"tested \d+ (?:strategies|variants|configurations|parameter sets)|"
    r"\d+ (?:strategies|variants|configurations|parameter sets))\b",
    re.IGNORECASE,
)
_CORRECTION_TERMS = re.compile(
    r"\b(deflated sharpe|bonferroni|false discovery|"
    r"multiple testing correction|multiple comparisons correction|"
    r"family[- ]wise error|holdout set|pre[- ]registered|"
    r"predefined hypothesis)\b",
    re.IGNORECASE,
)


def _first_matches(pattern: re.Pattern, text: str, limit: int = 3) -> list[str]:
    """Return distinct matched phrases for transparent rule explanations."""
    matches = []
    seen = set()
    for match in pattern.finditer(text or ""):
        phrase = match.group(0)
        key = phrase.casefold()
        if key not in seen:
            matches.append(phrase)
            seen.add(key)
        if len(matches) >= limit:
            break
    return matches


def _memory_challenge(memory: dict[str, Any], index: int) -> dict[str, Any] | None:
    """Translate a retrieved historical memory into a review question."""
    memory_type = str(memory.get("memory_type", "")).casefold()
    content = str(memory.get("content", "")).strip()
    topic = str(memory.get("topic", "")).strip()
    if not content or memory_type not in {
        "failed_experiment", "belief", "decision", "methodology"
    }:
        return None

    common = {
        "id": f"MEMORY-{memory.get('id') or index}",
        "category": "historical_memory",
        "severity": "medium",
        "status": "needs_human_review",
        "memory_id": memory.get("id"),
        "memory_type": memory_type,
        "title": topic or "Relevant historical research memory",
        "evidence": content[:700],
        "source": memory.get("source"),
        "matched_terms": memory.get("matched_terms", []),
        "relevance_score": memory.get("relevance_score"),
    }

    if memory_type == "failed_experiment":
        common.update({
            "title": f"Revisit prior failed experiment: {topic or 'related work'}",
            "question": (
                "Does the current analysis reproduce the failure mechanism "
                "described in this earlier experiment, and what evidence rules that out?"
            ),
            "rationale": (
                "A retrieved failed experiment matched the current research query. "
                "The previous failure should be compared with the new assumptions and data."
            ),
        })
    elif memory_type == "belief":
        common.update({
            "title": f"Reconcile prior research belief: {topic or 'related topic'}",
            "question": (
                "Does the current conclusion agree with this earlier belief? "
                "If it differs, what new evidence explains the change?"
            ),
            "rationale": (
                "A relevant prior belief was retrieved. Preserve the history of the "
                "researcher's view rather than silently replacing it."
            ),
        })
    elif memory_type == "decision":
        common.update({
            "title": f"Revisit prior research decision: {topic or 'related decision'}",
            "question": (
                "Is the earlier decision still valid under the current data and assumptions, "
                "or has something materially changed?"
            ),
            "rationale": (
                "A prior decision matched the current research topic and may constrain "
                "or inform the present analysis."
            ),
        })
    else:
        common.update({
            "title": f"Check prior methodology: {topic or 'related method'}",
            "question": (
                "Has the current analysis followed this previously recorded methodology? "
                "If not, explain why the deviation is appropriate."
            ),
            "rationale": (
                "A relevant methodological memory was retrieved and should be checked "
                "against the current research procedure."
            ),
        })

    return common


def build_research_challenges(
    query: str,
    plan: str = "",
    research_text: str = "",
    memories: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Generate explainable review challenges from deterministic playbooks
    and researcher memories.

    Findings are prompts for human review, not proof that a methodological
    error occurred. The finance-specific playbooks only run when the material
    appears to concern financial or quantitative research.
    """
    text = "\n".join([query or "", plan or "", research_text or ""])
    findings: list[dict[str, Any]] = []

    is_finance_research = bool(_FINANCE_TERMS.search(text))
    is_backtest_research = bool(_BACKTEST_TERMS.search(text))

    if is_finance_research and is_backtest_research:
        lookahead_matches = _first_matches(_LOOKAHEAD_RISK_TERMS, text)
        if lookahead_matches:
            findings.append({
                "id": "PLAYBOOK-LOOKAHEAD-001",
                "category": "lookahead_bias",
                "severity": "high",
                "status": "needs_human_review",
                "title": "Review point-in-time data and temporal leakage",
                "question": (
                    "Could any feature, constituent list, filing, price adjustment, "
                    "or other input contain information that was not available at "
                    "the simulated decision time?"
                ),
                "rationale": (
                    "The research text contains an explicit temporal-leakage or "
                    "point-in-time data risk signal. Confirm the data timestamps "
                    "and availability rules before trusting the backtest."
                ),
                "triggered_by": lookahead_matches,
                "evidence": (
                    "Matched terms in the query, plan, or generated research text: "
                    + ", ".join(lookahead_matches)
                ),
                "source": "lookahead_bias_playbook_v1",
            })
        else:
            findings.append({
                "id": "PLAYBOOK-LOOKAHEAD-001",
                "category": "lookahead_bias",
                "severity": "medium",
                "status": "needs_human_review",
                "title": "Confirm point-in-time data integrity",
                "question": (
                    "Were all inputs available as of each simulated decision date, "
                    "including filings, corporate actions, index membership, and "
                    "revised data?"
                ),
                "rationale": (
                    "A financial backtest or strategy evaluation is discussed, but "
                    "the available research text does not explicitly establish point-in-time "
                    "data handling. This is a documentation check, not a detected violation."
                ),
                "triggered_by": _first_matches(_BACKTEST_TERMS, text),
                "evidence": (
                    "Backtesting is discussed; point-in-time data controls were not "
                    "explicitly identified in the supplied research text."
                ),
                "source": "lookahead_bias_playbook_v1",
            })

        multiple_testing_matches = _first_matches(_MULTIPLE_TESTING_TERMS, text)
        correction_matches = _first_matches(_CORRECTION_TERMS, text)
        if multiple_testing_matches and not correction_matches:
            findings.append({
                "id": "PLAYBOOK-MULTITEST-001",
                "category": "multiple_testing",
                "severity": "high",
                "status": "needs_human_review",
                "title": "Review strategy selection and multiple-testing risk",
                "question": (
                    "How many hypotheses, parameter sets, or strategy variants were "
                    "tried before this result was selected, and how is selection bias "
                    "accounted for?"
                ),
                "rationale": (
                    "The research text refers to optimization or multiple variants "
                    "without describing a multiple-testing adjustment or independent "
                    "selection procedure."
                ),
                "triggered_by": multiple_testing_matches,
                "evidence": (
                    "Matched terms: " + ", ".join(multiple_testing_matches)
                ),
                "source": "multiple_testing_playbook_v1",
            })
        elif not correction_matches:
            findings.append({
                "id": "PLAYBOOK-MULTITEST-001",
                "category": "multiple_testing",
                "severity": "medium",
                "status": "needs_human_review",
                "title": "Disclose the number of strategy trials",
                "question": (
                    "How many strategies, hypotheses, or parameter configurations "
                    "were tested, and was the final strategy selected using the "
                    "reported evaluation period?"
                ),
                "rationale": (
                    "The research text discusses a financial backtest but does not "
                    "document the number of trials or a correction for selection bias. "
                    "This is a missing-methodology check, not proof of overfitting."
                ),
                "triggered_by": _first_matches(_BACKTEST_TERMS, text),
                "evidence": (
                    "No multiple-testing correction or trial-count disclosure was "
                    "identified in the supplied research text."
                ),
                "source": "multiple_testing_playbook_v1",
            })

    for index, memory in enumerate(memories or [], start=1):
        challenge = _memory_challenge(memory, index)
        if challenge:
            findings.append(challenge)

    return findings


def format_challenges_markdown(challenges: list[dict[str, Any]]) -> str:
    """Render structured challenges as a deterministic report appendix."""
    if not challenges:
        return ""

    lines = [
        "## Research Judgment & Challenges",
        "",
        "> These are automated review prompts, not proof of an error or investment advice. "
        "Resolve them against the underlying data and source material.",
        "",
    ]

    for index, finding in enumerate(challenges, start=1):
        lines.extend([
            f"### {index}. {finding.get('title', 'Research challenge')}",
            "",
            (
                f"**Severity:** {finding.get('severity', 'medium').upper()}  "
                f"**Status:** {finding.get('status', 'needs_human_review').replace('_', ' ')}"
            ),
            "",
            f"**Question:** {finding.get('question', '')}",
            "",
            f"**Why it was raised:** {finding.get('rationale', '')}",
            "",
            f"**Evidence / trigger:** {finding.get('evidence', '')}",
        ])

        matched_terms = finding.get("matched_terms") or finding.get("triggered_by")
        if matched_terms:
            lines.extend(["", "**Matched terms:** " + ", ".join(matched_terms)])

        if finding.get("source"):
            lines.extend(["", f"**Record source:** {finding['source']}"])

        lines.append("")

    return "\n".join(lines).strip()

def research_challenger_agent(state: dict[str, Any]) -> dict[str, Any]:
    """
    LangGraph node that checks the draft against discipline playbooks and
    retrieved researcher memories. It does not approve or reject research;
    it creates explainable questions for the human and reviewer.
    """
    research_text = "\\n\\n".join(
        [
            *(state.get("search_results") or []),
            state.get("draft_report") or "",
        ]
    )
    challenges = build_research_challenges(
        query=state.get("query", ""),
        plan=state.get("plan") or "",
        research_text=research_text,
        memories=state.get("retrieved_memories") or [],
    )
    return {
        "research_challenges": challenges,
        "current_agent": "challenger",
    }
