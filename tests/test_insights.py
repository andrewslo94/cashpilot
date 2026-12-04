"""
Tests for cashpilot/insights.py: choosing the "3 things to know", the good
news ("positives"), the header's flag count, and the windowed app's home
screen (health cards and next steps).

Run all tests with:   python -m unittest discover tests
"""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from cashpilot import categorizer, insights, risk, storage
from cashpilot import profile as prof
from cashpilot import statements as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_FOLDER = PROJECT_ROOT / "tests" / "fixtures" / "small_cafe"
ANSWER_KEY = json.loads((PROJECT_ROOT / "sample_data" / "expected_totals.json").read_text())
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


def make_transactions(rows):
    """Transactions from (date, amount, category) rows."""
    return [{"date": d, "description": "TEST", "amount": a, "counterparty": "", "account": "",
             "category": c} for d, a, c in rows]


# Two complete months (Oct and Nov 2026) of a tiny café, worked out by hand.
GROWING = make_transactions([("2026-10-01", 1000.0, "Card Sales"), ("2026-10-31", -400.0, "Rent"),
                             ("2026-11-01", 1200.0, "Card Sales"), ("2026-11-30", -400.0, "Rent")])
BURNING = make_transactions([("2026-10-01", 1000.0, "Card Sales"), ("2026-10-31", -1600.0, "Rent"),
                             ("2026-11-01", 1000.0, "Card Sales"), ("2026-11-30", -1600.0, "Rent")])


def cafe_profile(opening_cash):
    """A profile whose opening cash is dated the day before the transactions start."""
    return {"opening_cash": opening_cash, "opening_cash_date": "2026-09-30", "loans": [],
            "target_gross_margin_pct": 65, "target_net_margin_pct": 8, "is_sample": False}


def cards_by_key(cards):
    return {card["key"]: card for card in cards}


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


class TestHealthCards(unittest.TestCase):
    """The home screen's four cards, checked against hand-worked numbers."""

    def cards(self, transactions, opening_cash=5000.0, budget=None, flags=()):
        return cards_by_key(insights.health_cards(cafe_profile(opening_cash), transactions, TYPES,
                                                  budget or {}, SETTINGS, list(flags)))

    def test_order_titles_and_fields(self):
        cards = insights.health_cards(cafe_profile(5000.0), GROWING, TYPES, {}, SETTINGS, [])
        self.assertEqual([card["key"] for card in cards], ["cash", "profit", "budget", "attention"])
        self.assertEqual([card["title"] for card in cards],
                         ["Will I run out of cash?", "Am I making money?", "Am I on budget?",
                          "What needs my attention?"])
        for card in cards:
            self.assertEqual(set(card), {"key", "title", "level", "headline", "detail", "action"})
            self.assertIn(card["level"], insights.CARD_LEVELS)

    def test_a_healthy_month(self):
        # Cash: 5,000 + 600 (Oct) + 800 (Nov) = 6,400. Net cash flow averages +700, so there's
        # no runway limit. Cushion = 2 months x $400 rent = $800.
        # Nov: revenue 1,200 - rent 400 = 800; gross margin 100%, net margin 66.7%.
        cards = self.cards(GROWING, budget={"Card Sales": 1000, "Rent": 500})
        cash = cards["cash"]
        self.assertEqual((cash["level"], cash["action"]), ("good", "cash"))
        self.assertEqual(cash["headline"],
                         "$6,400 in the bank, and more is coming in than going out.")
        self.assertEqual(cash["detail"],
                         "It stays above your safety cushion of $800 for the next 12 months. "
                         "This is based on only 2 complete months, so treat it as a rough guide.")
        profit = cards["profit"]
        self.assertEqual((profit["level"], profit["action"]), ("good", "performance"))
        self.assertEqual(profit["headline"],
                         "You made $800 in Nov 2026 after costs and loan payments.")
        self.assertEqual(profit["detail"], "Gross margin 100.0% (your target: 65%). "
                                           "Net margin 66.7% (your target: 8%).")
        self.assertEqual((cards["budget"]["level"], cards["budget"]["headline"]),
                         ("good", "On budget in Nov 2026."))
        attention = cards["attention"]
        self.assertEqual((attention["level"], attention["headline"]),
                         ("good", "Nothing needs your attention right now."))

    def test_burning_cash(self):
        # Cash: 3,000 - 600 - 600 = 1,800. Burn 600 a month -> runway 3.0 months (a warning:
        # not under 3). Cushion = 2 x 1,600 = 3,200, already above cash, and month 1 (Dec)
        # ends below it -> critical. Projected cash: 1,200, 600, 0, then -600 in Mar 2027.
        # Nov: lost 600; margins 100% and -60%.
        cards = self.cards(BURNING, opening_cash=3000.0)
        cash = cards["cash"]
        self.assertEqual(cash["level"], "critical")
        self.assertEqual(cash["headline"],
                         "$1,800 in the bank: about 3.0 months at your current pace.")
        self.assertEqual(cash["detail"],
                         "It's already below your safety cushion of $3,200. At this pace, it "
                         "runs out in Mar 2027. This is based on only 2 complete months, so "
                         "treat it as a rough guide.")
        profit = cards["profit"]
        self.assertEqual(profit["level"], "warning")
        self.assertEqual(profit["headline"],
                         "You lost $600 in Nov 2026 after costs and loan payments.")

    def test_cash_already_gone(self):
        cash = self.cards(BURNING, opening_cash=0.0)["cash"]
        self.assertEqual((cash["level"], cash["headline"]),
                         ("critical", "Your cash is at -$1,200."))

    def test_profit_below_target_and_no_revenue(self):
        # Net margin 66.7% misses a 70% target, so the light is amber even though money was made.
        profile = dict(cafe_profile(5000.0), target_net_margin_pct=70)
        profit = cards_by_key(insights.health_cards(profile, GROWING, TYPES, {}, SETTINGS,
                                                    []))["profit"]
        self.assertEqual(profit["level"], "warning")
        no_revenue = make_transactions([("2026-10-01", -500.0, "Rent"),
                                        ("2026-10-31", -100.0, "Rent")])
        profit = self.cards(no_revenue)["profit"]
        self.assertEqual(profit["level"], "warning")
        self.assertEqual(profit["headline"],
                         "You lost $600 in Oct 2026 after costs and loan payments.")
        self.assertEqual(profit["detail"],
                         "There was no revenue in Oct 2026, so margins can't be worked out.")

    def test_uncategorized_money_is_mentioned(self):
        transactions = GROWING + make_transactions([("2026-11-15", -50.0, "Uncategorized")])
        self.assertTrue(self.cards(transactions)["profit"]["detail"].endswith(
            " Uncategorized transactions aren't counted until you sort them."))

    def test_budget_problems_biggest_first(self):
        # Card Sales 1,200 vs 1,500 = -20% (under target); Rent 400 vs 300 = +33.3% (over).
        budget_card = self.cards(GROWING, budget={"Card Sales": 1500, "Rent": 300})["budget"]
        self.assertEqual(budget_card["level"], "warning")
        self.assertEqual(budget_card["headline"],
                         "1 category over budget and revenue below budget in Nov 2026.")
        self.assertEqual(budget_card["detail"],
                         "Card Sales: $300 under budget. Rent: $100 over budget.")
        only_over = self.cards(GROWING, budget={"Rent": 300})["budget"]
        self.assertEqual(only_over["headline"], "1 category over budget in Nov 2026.")

    def test_no_budget_yet(self):
        budget_card = self.cards(GROWING)["budget"]
        self.assertEqual((budget_card["level"], budget_card["headline"], budget_card["action"]),
                         ("none", "No budget yet.", "budget"))

    def test_attention_card(self):
        flags = [flag("a warning", risk.WARNING, 10), flag("a critical", risk.CRITICAL, 5),
                 flag("an info", risk.INFO, 1)]
        card = insights.attention_card(flags, "2026-11")
        self.assertEqual(card["level"], "critical")
        self.assertEqual(card["headline"], "3 things to look at: 1 critical, 1 warning, 1 info.")
        self.assertEqual(card["detail"], "Most important: a critical.")

        card = insights.attention_card([flag("an info", risk.INFO, 1)], "2026-11")
        self.assertEqual((card["level"], card["headline"]),
                         ("info", "Nothing urgent: 1 item to glance at when you have time."))

        marked = dict(flag("a warning", risk.WARNING, 10), review={"decision": "needs_action"})
        card = insights.attention_card([marked], "2026-11")
        self.assertEqual(card["detail"],
                         'Most important: a warning. You marked 1 as "Needs action".')

    def test_no_transactions_yet(self):
        cards = self.cards([])
        self.assertEqual((cards["cash"]["level"], cards["cash"]["headline"],
                          cards["cash"]["action"]), ("none", "$5,000 in the bank.", "import"))
        for key in ("profit", "budget", "attention"):
            self.assertEqual((cards[key]["level"], cards[key]["headline"], cards[key]["action"]),
                             ("none", "Not enough data yet.", "import"))

    def test_no_complete_month_yet(self):
        # Nov 10 to Nov 20 doesn't fully cover any month.
        partial = make_transactions([("2026-11-10", 100.0, "Card Sales"),
                                     ("2026-11-20", -50.0, "Rent")])
        cards = self.cards(partial)
        self.assertEqual(cards["cash"]["headline"], "$5,050 in the bank.")
        self.assertEqual([card["level"] for card in cards.values()], ["none"] * 4)


class TestNextSteps(unittest.TestCase):

    def test_no_transactions_means_import_first(self):
        steps = insights.next_steps(cafe_profile(0.0), [], {}, [])
        self.assertEqual([step["action"] for step in steps], ["import"])

    def test_every_step_in_order_and_the_short_list(self):
        transactions = GROWING + make_transactions([("2026-11-15", -50.0, "Uncategorized"),
                                                    ("2026-11-16", -60.0, "Uncategorized")])
        flags = [flag("a", risk.WARNING, 1), flag("b", risk.CRITICAL, 1), flag("c", risk.INFO, 1)]
        steps = insights.next_steps(cafe_profile(0.0), transactions, {}, flags,
                                    today=date(2027, 1, 15), count=10)
        self.assertEqual([step["action"] for step in steps],
                         ["import", "transactions", "attention", "budget", "share"])
        self.assertEqual([step["text"] for step in steps[:3]], [
            "Your transactions end on 2026-11-30. Import your latest bank file to bring your "
            "numbers up to date.",
            "Sort 2 uncategorized transactions so they count in your numbers.",
            "Look at the 2 things that need your attention.",       # the info flag isn't counted
        ])
        short = insights.next_steps(cafe_profile(0.0), transactions, {}, flags,
                                    today=date(2027, 1, 15))
        self.assertEqual(short, steps[:insights.NEXT_STEP_COUNT])

    def test_singular_wording(self):
        transactions = GROWING + make_transactions([("2026-11-15", -50.0, "Uncategorized")])
        steps = insights.next_steps(cafe_profile(0.0), transactions, {"Rent": 400},
                                    [flag("a", risk.WARNING, 1)], today=date(2026, 12, 3))
        self.assertEqual([step["text"] for step in steps], [
            "Sort 1 uncategorized transaction so it counts in your numbers.",
            "Look at the 1 thing that needs your attention.",
            "Make a report to share with your bank, investors, or advisors.",
        ])

    def test_when_data_counts_as_out_of_date(self):
        # The last transaction is 2026-11-30; it's out of date after 31 days.
        def first_action(today, profile=None):
            steps = insights.next_steps(profile or cafe_profile(0.0), GROWING, {"Rent": 400}, [],
                                        today=today)
            return steps[0]["action"]
        self.assertEqual(first_action(date(2026, 12, 31)), "share")
        self.assertEqual(first_action(date(2027, 1, 1)), "import")
        # A sample business can't get newer data, so it's never told to import.
        sample = dict(cafe_profile(0.0), is_sample=True)
        self.assertEqual(first_action(date(2027, 6, 1), sample), "share")

    def test_no_complete_month_yet(self):
        partial = make_transactions([("2026-11-10", 100.0, "Card Sales")])
        steps = insights.next_steps(cafe_profile(0.0), partial, {}, [], today=date(2026, 11, 12))
        self.assertEqual([step["action"] for step in steps], ["import"])
        self.assertTrue(steps[0]["text"].startswith("Import more transactions"))


class TestCheckIn(unittest.TestCase):
    """The Monthly check-in's steps and their statuses (worked out from the data alone)."""

    def steps(self, transactions, budget=None, flags=(), audit=(), today=date(2026, 12, 3),
              profile=None):
        return insights.check_in(profile or cafe_profile(5000.0), transactions, TYPES,
                                 budget or {}, SETTINGS, list(flags), list(audit), today=today)

    def by_key(self, steps):
        return {step["key"]: step for step in steps}

    def test_the_seven_steps_in_order(self):
        steps = self.steps(GROWING)
        self.assertEqual([step["key"] for step in steps],
                         ["import", "sort", "performance", "budget", "cash", "attention",
                          "share"])
        for step in steps:
            self.assertIn(step["status"], insights.CHECK_IN_STATUSES)

    def test_nothing_imported_yet(self):
        steps = self.steps([])
        self.assertEqual([step["status"] for step in steps], ["to_do"] + ["waiting"] * 6)
        self.assertEqual(steps[1]["detail"], "After you import at least one complete month.")
        self.assertEqual(insights.check_in_progress(steps), (0, 1))

    def test_a_healthy_month(self):
        steps = self.by_key(self.steps(GROWING))
        self.assertEqual((steps["import"]["status"], steps["import"]["detail"]),
                         ("done", "Your transactions run to 2026-11-30."))
        self.assertEqual(steps["sort"]["status"], "done")
        self.assertEqual(steps["performance"]["title"], "See how Nov 2026 went")
        self.assertEqual((steps["performance"]["status"], steps["performance"]["detail"]),
                         ("look", "You made $800 in Nov 2026 after costs and loan payments."))
        self.assertEqual((steps["budget"]["status"], steps["budget"]["action"]),
                         ("to_do", "budget"))                    # no budget yet
        self.assertEqual(steps["cash"]["detail"],
                         "$6,400 in the bank, and more is coming in than going out.")
        self.assertEqual((steps["attention"]["status"], steps["attention"]["detail"]),
                         ("done", "Nothing urgent is open."))
        self.assertEqual(steps["share"]["status"], "optional")
        # Done: import, sort, attention. To do: the budget.
        self.assertEqual(insights.check_in_progress(list(steps.values())), (3, 4))

    def test_things_to_do(self):
        transactions = GROWING + make_transactions([("2026-11-15", -50.0, "Uncategorized")])
        flags = [flag("an info", risk.INFO, 1), flag("a warning", risk.WARNING, 10)]
        report = {"timestamp": "2026-12-01 09:00:00", "action": "report_generated",
                  "details": "Owner report"}
        steps = self.by_key(self.steps(transactions, {"Card Sales": 1500, "Rent": 300}, flags,
                                       [report]))
        self.assertEqual((steps["sort"]["status"], steps["sort"]["detail"]),
                         ("to_do", "1 transaction to sort, so it counts in your numbers."))
        self.assertEqual((steps["budget"]["status"], steps["budget"]["detail"]),
                         ("look", "1 category over budget and revenue below budget in Nov 2026."))
        self.assertEqual((steps["attention"]["status"], steps["attention"]["detail"]),
                         ("to_do", "1 thing needs a look, starting with: a warning."))
        self.assertEqual((steps["share"]["status"], steps["share"]["detail"]),
                         ("done", "You made a report this month."))

    def test_a_report_from_last_month_doesnt_count(self):
        report = {"timestamp": "2026-11-28 09:00:00", "action": "report_generated",
                  "details": "Owner report"}
        self.assertEqual(self.by_key(self.steps(GROWING, audit=[report]))["share"]["status"],
                         "optional")

    def test_old_data_and_samples(self):
        old = self.by_key(self.steps(GROWING, today=date(2027, 1, 15)))["import"]
        self.assertEqual((old["status"], old["detail"]),
                         ("to_do", "Your transactions end on 2026-11-30. Import your latest bank "
                                   "file."))
        sample = dict(cafe_profile(5000.0), is_sample=True)
        step = self.by_key(self.steps(GROWING, today=date(2027, 1, 15), profile=sample))["import"]
        self.assertEqual((step["status"], step["detail"]),
                         ("done", "Sample data: it ends on 2026-11-30 and can't be updated."))


class TestSampleBusinesses(unittest.TestCase):
    """What each sample's dashboard should lead with."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        config = storage.load_config()
        cls.results = {}
        cls.good_news = {}
        cls.cards = {}
        cls.inputs = {}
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
            cls.cards[slug] = cards_by_key(insights.health_cards(
                profile, transactions, types, budget, settings, flags))
            cls.inputs[slug] = (profile, transactions, types, budget, settings, flags)

    def levels(self, slug):
        return [card["level"] for card in self.cards[slug].values()]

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

    # --- Home screen cards (planted issues from sample_data/PLANTED_ISSUES.md) ---

    def test_riverbend_cards(self):
        # Healthy cash; the Nov margin dip, the Repairs overrun, and Card Sales below budget.
        self.assertEqual(self.levels("riverbend_coffee"), ["good", "warning", "warning", "warning"])
        cards = self.cards["riverbend_coffee"]
        self.assertTrue(cards["profit"]["detail"].startswith(
            "Gross margin 57.7% (your target: 65%). Net margin -16.6% (your target: 8%)."))
        self.assertEqual(cards["budget"]["headline"],
                         "1 category over budget and revenue below budget in Nov 2026.")
        self.assertIn("Repairs & Maintenance", cards["budget"]["detail"])

    def test_nimbus_cards(self):
        # Runway under 6 months and the Cloud Hosting overrun.
        self.assertEqual(self.levels("nimbus_labs"), ["warning", "warning", "warning", "warning"])
        cards = self.cards["nimbus_labs"]
        november = ANSWER_KEY["nimbus_labs"]["months"]["2026-11"]
        cash = risk.money(november["ending_cash"])
        self.assertEqual(cards["cash"]["headline"],
                         f"{cash} in the bank: about 5.0 months at your current pace.")
        self.assertIn("below your safety cushion", cards["cash"]["detail"])
        self.assertIn("in Feb 2027", cards["cash"]["detail"])
        cloud_budget = self.inputs["nimbus_labs"][3]["Cloud Hosting"]
        over = -november["by_category"]["Cloud Hosting"] - cloud_budget
        self.assertEqual(cards["budget"]["detail"],
                         f"Cloud Hosting: {risk.money(over)} over budget.")
        # Nov has only revenue and running costs (no loans, equipment, or draws), so net cash
        # income equals the answer key's net cash flow.
        lost = risk.money(-november["net_cash_flow"])
        self.assertEqual(cards["profit"]["headline"],
                         f"You lost {lost} in Nov 2026 after costs and loan payments.")

    def test_brightpath_cards(self):
        # Profitable and on budget; the one critical item is customer concentration.
        self.assertEqual(self.levels("brightpath_agency"), ["good", "good", "good", "critical"])
        attention = self.cards["brightpath_agency"]["attention"]
        self.assertEqual(attention["headline"], "1 thing to look at: 1 critical.")
        self.assertEqual(attention["detail"],
                         "Most important: One customer is 44.8% of revenue: Lumen Health Partners.")

    def test_reviewed_flags_leave_the_home_screen(self):
        profile, transactions, types, budget, settings, flags = self.inputs["brightpath_agency"]
        reviews = {item["id"]: {"decision": "reviewed_ok", "found": item["found"]}
                   for item in flags}
        open_flags, hidden = risk.apply_reviews(flags, reviews)
        self.assertEqual((open_flags, hidden), ([], len(flags)))
        cards = cards_by_key(insights.health_cards(profile, transactions, types, budget,
                                                   settings, open_flags))
        self.assertEqual(cards["attention"]["level"], "good")

    def test_sample_next_steps(self):
        steps = {slug: [step["action"] for step in insights.next_steps(
                     self.inputs[slug][0], self.inputs[slug][1], self.inputs[slug][3],
                     self.inputs[slug][5], today=date(2026, 12, 3))]
                 for slug in prof.SAMPLE_SLUGS}
        # Riverbend has a few planted uncategorizable descriptions to sort.
        self.assertEqual(steps["riverbend_coffee"], ["transactions", "attention", "share"])
        self.assertEqual(steps["nimbus_labs"], ["attention", "share"])
        self.assertEqual(steps["brightpath_agency"], ["attention", "share"])

    def test_sample_check_ins(self):
        profile, transactions, types, budget, settings, flags = self.inputs["riverbend_coffee"]
        steps = {step["key"]: step for step in insights.check_in(
            profile, transactions, types, budget, settings, flags, [], today=date(2026, 12, 3))}
        # Riverbend's 6 planted uncategorizable rows, and its 5 warnings (the first one ranked
        # first in "3 things to know" too).
        self.assertEqual(steps["sort"]["detail"],
                         "6 transactions to sort, so they count in your numbers.")
        self.assertEqual(steps["attention"]["detail"],
                         "5 things need a look, starting with: Net margin below target in "
                         "Nov 2026.")
        self.assertEqual(steps["performance"]["title"], "See how Nov 2026 went")


if __name__ == "__main__":
    unittest.main()
