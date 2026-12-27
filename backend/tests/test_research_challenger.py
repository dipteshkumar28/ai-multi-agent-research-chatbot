import unittest

from discipline.challenger import (
    build_research_challenges,
    format_challenges_markdown,
)


class ResearchChallengerTests(unittest.TestCase):
    def test_generic_non_financial_research_does_not_trigger_quant_playbooks(self):
        findings = build_research_challenges(
            query="Compare retrieval-augmented generation architectures",
            research_text="The report compares chunking and embedding strategies.",
        )
        self.assertEqual(findings, [])

    def test_financial_backtest_gets_point_in_time_and_multiple_testing_checks(self):
        findings = build_research_challenges(
            query="Evaluate a quantitative trading strategy backtest",
            research_text="The strategy achieved a Sharpe ratio of 2.0 out-of-sample.",
        )
        categories = {finding["category"] for finding in findings}
        self.assertIn("lookahead_bias", categories)
        self.assertIn("multiple_testing", categories)

    def test_explicit_temporal_risk_is_elevated_and_explained(self):
        findings = build_research_challenges(
            query="Review this equity strategy backtest",
            research_text="The backtest used current index constituents and future data.",
        )
        lookahead = next(
            finding for finding in findings
            if finding["category"] == "lookahead_bias"
        )
        self.assertEqual(lookahead["severity"], "high")
        self.assertTrue(lookahead["triggered_by"])

    def test_multiple_testing_signal_without_correction_is_elevated(self):
        findings = build_research_challenges(
            query="Review a trading strategy backtest",
            research_text="We tested 25 variants and selected the best Sharpe ratio.",
        )
        multiple_testing = next(
            finding for finding in findings
            if finding["category"] == "multiple_testing"
        )
        self.assertEqual(multiple_testing["severity"], "high")

    def test_multiple_testing_correction_is_recognized(self):
        findings = build_research_challenges(
            query="Review a portfolio strategy backtest",
            research_text=(
                "We tested 20 variants and applied a deflated Sharpe adjustment."
            ),
        )
        self.assertNotIn(
            "multiple_testing",
            {finding["category"] for finding in findings},
        )

    def test_relevant_failed_experiment_becomes_memory_challenge(self):
        findings = build_research_challenges(
            query="Evaluate the momentum strategy",
            memories=[{
                "id": "abc123",
                "memory_type": "failed_experiment",
                "topic": "Momentum strategy",
                "content": "The strategy failed during volatile market periods.",
                "source": "research-log.md",
                "matched_terms": ["momentum", "strategy"],
                "relevance_score": 12,
            }],
        )
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "historical_memory")
        self.assertIn("volatile market periods", findings[0]["evidence"])

    def test_markdown_output_contains_review_warning_and_evidence(self):
        findings = [{
            "title": "Test challenge",
            "severity": "medium",
            "status": "needs_human_review",
            "question": "What evidence supports this?",
            "rationale": "A test rule matched.",
            "evidence": "Matched phrase: backtest",
        }]
        rendered = format_challenges_markdown(findings)
        self.assertIn("not proof of an error", rendered)
        self.assertIn("What evidence supports this?", rendered)
        self.assertIn("Matched phrase: backtest", rendered)


if __name__ == "__main__":
    unittest.main()
