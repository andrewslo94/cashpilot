"""
Tests for cashpilot/ui_helpers.py: number/date formatting and the input helpers.

The input helpers normally wait for the keyboard. Here, unittest.mock.patch
replaces Python's input() with a list of pretend answers, and
redirect_stdout captures anything printed, so the tests run on their own.

Run all tests with:   python -m unittest discover tests
"""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from cashpilot import ui_helpers as ui


def run_with_answers(function, answers, *args, **kwargs):
    """Call function as if the user typed `answers` one by one. Returns (result, printed text)."""
    printed = io.StringIO()
    with patch("builtins.input", side_effect=answers), redirect_stdout(printed):
        result = function(*args, **kwargs)
    return result, printed.getvalue()


class TestFormatting(unittest.TestCase):

    def test_format_money(self):
        self.assertEqual(ui.format_money(12345.6), "$12,346")
        self.assertEqual(ui.format_money(-1234.4), "-$1,234")
        self.assertEqual(ui.format_money(0), "$0")
        self.assertEqual(ui.format_money(-0.4), "$0")          # no "-$0"
        self.assertEqual(ui.format_money(1234.5, cents=True), "$1,234.50")
        self.assertEqual(ui.format_money(None), "N/A")

    def test_format_pct(self):
        self.assertEqual(ui.format_pct(12.345), "12.3%")
        self.assertEqual(ui.format_pct(-5), "-5.0%")
        self.assertEqual(ui.format_pct(None), "N/A")

    def test_format_value(self):
        self.assertEqual(ui.format_value(5000), "5,000")
        self.assertEqual(ui.format_value(2.0), "2")
        self.assertEqual(ui.format_value(1.25), "1.25")
        self.assertEqual(ui.format_value(0.02), "0.02")

    def test_parse_number(self):
        self.assertEqual(ui.parse_number("$1,250.50"), 1250.5)
        self.assertEqual(ui.parse_number("12%"), 12.0)
        self.assertEqual(ui.parse_number("-5"), -5.0)
        self.assertIsNone(ui.parse_number("abc"))
        self.assertIsNone(ui.parse_number(""))
        self.assertIsNone(ui.parse_number("inf"))

    def test_parse_date(self):
        self.assertEqual(ui.parse_date("2026-11-30"), "2026-11-30")
        self.assertEqual(ui.parse_date("11/30/2026"), "2026-11-30")
        self.assertIsNone(ui.parse_date("2026-13-45"))
        self.assertIsNone(ui.parse_date("02/30/2026"))
        self.assertIsNone(ui.parse_date("yesterday"))


class TestAskNumbers(unittest.TestCase):

    def test_float_asks_again_until_valid(self):
        value, printed = run_with_answers(ui.ask_float, ["abc", "-5", "$1,250.50"],
                                          "Opening cash", minimum=0)
        self.assertEqual(value, 1250.5)
        self.assertIn("Please enter a number, like 1250 or 12.5.", printed)
        self.assertIn("Please enter a number of at least 0.", printed)

    def test_float_range_and_default(self):
        value, printed = run_with_answers(ui.ask_float, ["150", ""], "Target %",
                                          minimum=0, maximum=100, default=65)
        self.assertEqual(value, 65)
        self.assertIn("from 0 to 100", printed)

    def test_int_rejects_decimals_and_out_of_range(self):
        value, printed = run_with_answers(ui.ask_int, ["2.5", "0", "3"], "Months",
                                          minimum=1, maximum=12)
        self.assertEqual(value, 3)
        self.assertIsInstance(value, int)
        self.assertIn("whole number", printed)

    def test_q_cancels(self):
        for function in (ui.ask_float, ui.ask_int, ui.ask_text, ui.ask_date, ui.ask_yes_no):
            with self.subTest(helper=function.__name__):
                with self.assertRaises(ui.Cancelled):
                    run_with_answers(function, ["q"], "Question")
        with self.assertRaises(ui.Cancelled):
            run_with_answers(ui.ask_choice, ["Cancel"], "Pick", ["a", "b"])


class TestAskOther(unittest.TestCase):

    def test_text_trims_and_rejects_blank(self):
        value, printed = run_with_answers(ui.ask_text, ["", "  Bob's Bikes  "], "Name")
        self.assertEqual(value, "Bob's Bikes")
        self.assertIn("can't be blank", printed)

    def test_text_length_limit(self):
        value, _ = run_with_answers(ui.ask_text, ["x" * 81, "short"], "Name")
        self.assertEqual(value, "short")

    def test_yes_no(self):
        self.assertTrue(run_with_answers(ui.ask_yes_no, ["maybe", "Y"], "OK?")[0])
        self.assertFalse(run_with_answers(ui.ask_yes_no, ["no"], "OK?")[0])
        self.assertFalse(run_with_answers(ui.ask_yes_no, [""], "OK?", default=False)[0])

    def test_date(self):
        value, printed = run_with_answers(ui.ask_date, ["2026-13-45", "11/30/2026"], "Date")
        self.assertEqual(value, "2026-11-30")
        self.assertIn("real date", printed)
        self.assertEqual(run_with_answers(ui.ask_date, [""], "Date",
                                          default="2026-12-01")[0], "2026-12-01")

    def test_choice_returns_position(self):
        value, printed = run_with_answers(ui.ask_choice, ["5", "0", "2"], "Pick",
                                          ["Coffee", "SaaS", "Agency"])
        self.assertEqual(value, 1)
        self.assertIn(" 2) SaaS", printed)
        self.assertIn("from 1 to 3", printed)

    def test_menu_key(self):
        value, printed = run_with_answers(ui.ask_menu_key, ["", "x", "3"], ["1", "3", "0"])
        self.assertEqual(value, "3")
        self.assertIn("'x' is not an option", printed)


class TestLayout(unittest.TestCase):

    def test_menu_labels_unbuilt_items(self):
        _, printed = run_with_answers(ui.print_menu, [],
                                      [("1", "Ready", None), ("2", "Later", 7)])
        self.assertIn(" 1) Ready\n", printed)
        self.assertIn(" 2) Later  (not built yet)", printed)

    def test_wrapped_lines_fit_the_screen(self):
        _, printed = run_with_answers(ui.print_wrapped, [], "word " * 60)
        self.assertTrue(all(len(line) <= ui.SCREEN_WIDTH for line in printed.splitlines()))


if __name__ == "__main__":
    unittest.main()
