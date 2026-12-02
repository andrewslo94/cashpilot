"""
Tests for cashpilot/insights.py: choosing the "3 things to know", the good
news ("positives"), and the header's flag count.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from pathlib import Path

from cashpilot import categorizer, insights, risk, storage
from cashpilot import profile as prof
from cashpilot import statements as st

FIXTURE_FOLDER = Path(__file__).resolve().parent / "fixtures" / "small_cafe"
TYPES = categorizer.category_types(prof.load_template("coffee_shop"))
SETTINGS = storage.load_config()


def flag(title, severity, amount, subject=None):
    """A made-up flag with just what insights.py needs."""
    return risk.make_flag("test", title, severity, risk.FINANCIAL, title, f"{title} details",
                          "why", "safeguard", amount, subject=subject)


def good(text, amount):
    """A made-up positive."""
    return {"text": text, "amount": amount}


def texts(result):
    return [item["text"] for item in result["items"]]


class TestThreeThings(unittest.TestCase):

    def test_ranked_by_severity_then_dollars_one_per_subject(self):
        flags = [flag("big info", risk.INFO, 9000),
                 flag("small warning", risk.WARNING, 100),
                 flag("critical", risk.CRITICAL, 50),
                 flag("repairs spike", risk.WARNING, 500, subject="Repairs"),
                 flag("repairs over budget", risk.WARNING, 400, subject="Repairs")]
        result = insights.three_things(flags, [good("Revenue up", 1000)])
        self.assertIsNone(result["headline"])
        self.assertEqual(texts(result), ["critical", "repairs spike", "small warning"])
        self.assertEqual([item["level"] for item in result["items"]],
                         [risk.CRITICAL, risk.WARNING, risk.WARNING])
        self.assertEqual(result["items"][0]["detail"], "critical details")

    def test_empty_places_are_filled_with_info_then_good_news(self):
        result = insights.three_things([flag("warning", risk.WARNING, 10),
                                        flag("info", risk.INFO, 10)],
                                       [good("Cash-flow positive", 500), good("On budget", 0)])
        self.assertEqual(texts(result), ["warning", "info", "Cash-flow positive"])
        self.assertEqual(result["items"][2]["level"], "good")

    def test_no_urgent_issues(self):
        result = insights.three_things([flag("large payment", risk.INFO, 6000)],
                                       [good("Margin beats target", 900),
                                        good("Revenue up", 1200)])
        self.assertEqual(result["headline"], insights.NO_URGENT_ISSUES)
        # The good news is already in order (positives() sorts it), then info flags.
        self.assertEqual(texts(result), ["Margin beats target", "Revenue up", "large payment"])
        empty = insights.three_things([], [])
        self.assertEqual((empty["headline"], empty["items"]), (insights.NO_URGENT_ISSUES, []))

    def test_counts_and_status_text(self):
        flags = [flag("a", risk.CRITICAL, 1), flag("b", risk.WARNING, 1),
                 flag("c", risk.WARNING, 1), flag("d", risk.INFO, 1)]
        counts = insights.flag_counts(flags)
        self.assertEqual(counts, {"critical": 1, "warning": 2, "info": 1})
        self.assertEqual(insights.status_text(counts), "1 critical, 2 warnings, 1 info")
        self.assertEqual(insights.status_text(insights.flag_counts(flags[1:2])), "1 warning")
        self.assertEqual(insights.status_text(insights.flag_counts([])), "No open flags")


class TestPositives(unittest.TestCase):

    def setUp(self):
        self.transactions = storage.load_transactions(FIXTURE_FOLDER)
        self.profile = {"opening_cash": 5000.0, "opening_cash_date": "2026-08-31", "loans": [],
                        "target_gross_margin_pct": 65, "target_net_margin_pct": 8}

    def test_a_bad_month_has_no_good_news(self):
        # Nov: revenue down, losing money, margins below target, Ingredients over budget.
        budget = {"Card Sales": 10000, "Ingredients & Supplies": 4000}
        self.assertEqual(insights.positives(self.profile, self.transactions, TYPES, budget,
                                            SETTINGS), [])

    def test_margins_that_meet_targets(self):
        easy = dict(self.profile, target_gross_margin_pct=40, target_net_margin_pct=-50)
        found = insights.positives(easy, self.transactions, TYPES, {}, SETTINGS)
        # Net margin -30% beats -50% by 20 points of 9,000 = 1,800; gross 50% beats 40% = 900.
        self.assertEqual([item["text"] for item in found],
                         ["Net margin of -30.0% in Nov 2026 meets your -50% target.",
                          "Gross margin of 50.0% in Nov 2026 meets your 40% target."])
        self.assertEqual([round(item["amount"], 2) for item in found], [1800, 900])

    def test_growth_cash_flow_and_budget(self):
        rows = [("2026-10-01", 1000.0, "Card Sales"), ("2026-10-31", -400.0, "Rent"),
                ("2026-11-01", 1200.0, "Card Sales"), ("2026-11-30", -400.0, "Rent")]
        transactions = [{"date": d, "description": "TEST", "amount": a, "counterparty": "",
                         "account": "", "category": c} for d, a, c in rows]
        budget = {"Card Sales": 1000, "Rent": 500}
        hard = dict(self.profile, target_gross_margin_pct=101, target_net_margin_pct=101)
        found = [item["text"] for item in insights.positives(hard, transactions, TYPES, budget,
                                                              SETTINGS)]
        self.assertEqual(found, [
            "Cash-flow positive: on average $700 more came in than went out each month "
            "(Oct 2026 to Nov 2026).",
            "Revenue up 20.0% in Nov 2026 vs Oct 2026 ($1,200 vs $1,000).",
            "Revenue was 20.0% above budget in Nov 2026.",
            "Every spending category was within budget in Nov 2026.",
        ])


class TestSampleBusinesses(unittest.TestCase):
    """What each sample's dashboard should lead with."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        config = storage.load_config()
        cls.results = {}
        cls.good_news = {}
        for slug in prof.SAMPLE_SLUGS:
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            types = categorizer.category_types(prof.load_template(profile["template_id"]))
            transactions = storage.load_transactions(folder)
            budget = st.load_budget(folder, types)
            settings = prof.effective_settings(profile, config)
            flags = risk.run_checks(profile, transactions, types, budget, settings)["flags"]
            cls.good_news[slug] = insights.positives(profile, transactions, types, budget,
                                                     settings)
            cls.results[slug] = insights.three_things(flags, cls.good_news[slug])

    def test_riverbend(self):
        # The Repairs budget overrun is left out: the Repairs spike already covers it.
        self.assertEqual(texts(self.results["riverbend_coffee"]),
                         ["Net margin below target in Nov 2026",
                          "Spending spike: Repairs & Maintenance",
                          "Gross margin below target in Nov 2026"])

    def test_nimbus(self):
        self.assertEqual(texts(self.results["nimbus_labs"]),
                         ["Low runway: about 5.0 months of cash left",
                          "Net margin below target in Nov 2026",
                          "Cash falls below your safety cushion in Feb 2027"])
        good_news = [item["text"] for item in self.good_news["nimbus_labs"]]
        self.assertIn("Revenue up 12.6% in Nov 2026 vs Oct 2026 ($31,081 vs $27,600).", good_news)
        self.assertIn("Revenue was 11.0% above budget in Nov 2026.", good_news)

    def test_brightpath(self):
        result = self.results["brightpath_agency"]
        self.assertEqual([item["level"] for item in result["items"]],
                         [risk.CRITICAL, "good", "good"])
        self.assertEqual(result["items"][0]["text"],
                         "One customer is 44.8% of revenue: Lumen Health Partners")


if __name__ == "__main__":
    unittest.main()
