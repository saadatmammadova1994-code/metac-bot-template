"""Exercise the opt-in and publishing paths with local doubles only."""
import asyncio
from contextlib import redirect_stdout
from importlib import import_module
from io import StringIO
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import research_sources


class ResearchBotTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "EXPERIMENTAL_NEWS_RESEARCH": "1",
            "GEMINI_API_KEY": "offline",
            "METACULUS_TOKEN": "offline",
        }, clear=True))
        self.sdk = SimpleNamespace(
            MetaculusQuestion=object, BinaryQuestion=type("Binary", (), {}),
            GeneralLlm=Mock(), MetaculusClient=Mock(), ForecastReport=type("Report", (), {}),
        )
        self.summary = Mock()
        self.enterContext(patch.dict(sys.modules, {
            "forecasting_tools": self.sdk,
            "main": SimpleNamespace(FallTemplateBot2026=object),
            "bot_helpers": SimpleNamespace(print_run_summary_banner=self.summary),
        }))
        sys.modules.pop("grounded_bot", None)
        sys.modules.pop("scripts.free_single_question_test", None)
        self.grounded = import_module("grounded_bot")
        self.bot = self.grounded.ResearchFallBot2026()
        self.bot.get_llm = Mock()
        self.invoke = self.bot.get_llm.return_value.invoke = AsyncMock()
        self.question = SimpleNamespace(question_text="Will France leave the EU?",
                                        resolution_criteria="")
        self.http = self.enterContext(patch.object(research_sources, "urlopen",
                                                   side_effect=TimeoutError))
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def research(self):
        return asyncio.run(self.bot.run_research(self.question))

    def test_disabled_never_contacts_planner_or_indexes(self):
        del os.environ["EXPERIMENTAL_NEWS_RESEARCH"]
        self.assertIn("No independent news", self.research())
        self.bot.get_llm.assert_not_called()
        self.http.assert_not_called()

    def test_only_matching_titles_reach_brief(self):
        metadata = dict(date="2026-11-16", domain="example.org", url="https://example.org/")
        rows = [dict(metadata, headline="France debates EU exit"),
                dict(metadata, headline="France to leave EU summit")]
        with patch.object(self.grounded, "fetch_news_with_fallback", return_value=rows) as fetch:
            brief = self.research()
        fetch.assert_called_once_with("france european union withdrawal",
                                      question_text=self.question.question_text)
        self.bot.get_llm.assert_not_called()
        self.assertIn("UNVERIFIED", brief)
        self.assertIn("France debates EU exit", brief)
        self.assertNotIn("summit", brief)
        self.assertIn("indexed=2, topic_candidates=1, off_topic_rejected=1", self.output.getvalue())

    def test_both_indexes_timeout_without_retry_or_invented_evidence(self):
        with self.assertLogs("grounded_bot", level="WARNING"):
            brief = self.research()
        self.assertEqual([call.args[0].host for call in self.http.call_args_list],
                         ["api.gdeltproject.org", "news.google.com"])
        self.assertIn("No relevant, dated headlines retrieved", brief)
        self.assertNotIn("https://", brief)

    def test_six_rejections_then_off_topic_rss_is_no_evidence(self):
        primary = [{"headline": f"France opens rail line {i}"} for i in range(6)]
        rss = [{"headline": "Germany debates EU exit"}]
        with (patch.object(research_sources, "fetch_recent_headlines", return_value=primary) as first,
              patch.object(research_sources, "fetch_google_news_rss", return_value=rss) as second):
            brief = self.research()
        first.assert_called_once()
        second.assert_called_once()
        self.assertIn("No relevant, dated headlines", brief)
        self.assertNotIn("rail line", brief)
        self.assertNotIn("Germany", brief)
        self.assertIn("topic_candidates=0", self.output.getvalue())

    def test_generic_planner_normalizes_one_query(self):
        self.question.question_text = "Will Japan launch a lunar mission?"
        self.invoke.return_value = "Japan lunar mission 2027"
        with patch.object(self.grounded, "fetch_news_with_fallback", return_value=[]) as fetch:
            self.research()
        self.invoke.assert_awaited_once()
        fetch.assert_called_once_with("japan lunar mission", question_text=self.question.question_text)

    def test_generic_planner_failure_uses_question_once(self):
        self.question.question_text = "Will Japan launch a lunar mission?"
        self.invoke.side_effect = TimeoutError
        with patch.object(self.grounded, "fetch_news_with_fallback", return_value=[]) as fetch:
            with self.assertLogs("grounded_bot", level="WARNING"):
                self.assertIn("No relevant", self.research())
        self.invoke.assert_awaited_once()
        fetch.assert_called_once_with("japan launch lunar mission",
                                      question_text=self.question.question_text)

    def test_unusable_query_skips_both_indexes(self):
        self.question.question_text = "Will it?"
        self.invoke.return_value = "?"
        with self.assertLogs("grounded_bot", level="WARNING"):
            self.assertIn("No relevant", self.research())
        self.http.assert_not_called()

    def test_research_runner_dry_run_one_standalone_test_question(self):
        runner = import_module("scripts.free_single_question_test")
        conditional = self.sdk.BinaryQuestion()
        conditional.conditional_type = "yes"
        selected = self.sdk.BinaryQuestion()
        selected.page_url = "https://example.org/test"
        questions = self.sdk.MetaculusClient.return_value.get_all_open_questions_from_tournament
        questions.return_value = [object(), conditional, selected, self.sdk.BinaryQuestion()]
        report = self.sdk.ForecastReport()
        report.errors = []
        with patch.object(self.grounded, "ResearchFallBot2026") as create:
            forecast = create.return_value.forecast_questions = AsyncMock(return_value=[report])
            runner.main()
        questions.assert_called_once_with("bot-testing-area")
        self.assertIs(create.call_args.kwargs["publish_reports_to_metaculus"], False)
        forecast.assert_awaited_once_with([selected], return_exceptions=True)
        self.assertIs(self.summary.call_args.kwargs["will_publish"], False)
        self.assertIn("NO forecast was submitted", self.output.getvalue())
        self.http.assert_not_called()
