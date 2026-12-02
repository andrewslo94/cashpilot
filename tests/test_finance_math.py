"""
Tests for cashpilot/finance_math.py, using textbook examples with known answers.

Known answers used here:
  - $10,000 loan at 6% for 12 months: $860.66 a month (spec section 11.1).
  - $100,000 loan at 6% for 30 years: $599.55 a month (the standard mortgage example).
  - NPV of 12 monthly payments of $100 matches the annuity formula
    PV = payment x (1 - (1 + r)^-n) / r.
  - $1,120 received in 12 months is worth exactly $1,000 today at 12% a year, so
    its NPV against a $1,000 cost is $0 and its IRR is exactly 12%.
  - Paying $1,000 to get $100 a month for 12 months: the monthly rate with an
    annuity factor of 10 over 12 months is 2.9229%, which is 41.30% a year.
  - Paying $100 to get $110 a month later: 10% a month, or 213.84% a year.
  - $250,000 raised at a $2,000,000 pre-money valuation sells 11.1% (PLANTED_ISSUES.md).

Run all tests with:   python -m unittest discover tests
"""

import unittest

from cashpilot import finance_math as fm


def annuity_value(payment, monthly_rate, months):
    """Present value of equal monthly payments, from the textbook formula."""
    return payment * (1 - (1 + monthly_rate) ** -months) / monthly_rate


class TestRates(unittest.TestCase):

    def test_rates(self):
        self.assertAlmostEqual(fm.monthly_rate_from_apr(6), 0.005)
        self.assertAlmostEqual(fm.monthly_discount_rate(10), 1.1 ** (1 / 12) - 1)
        self.assertAlmostEqual(fm.annualize(fm.monthly_discount_rate(10)), 0.10)
        self.assertAlmostEqual(fm.annualize(0.01), 0.126825, places=6)


class TestLoans(unittest.TestCase):

    def test_loan_payment_known_answers(self):
        self.assertAlmostEqual(fm.loan_payment(10000, 6, 12), 860.66, places=2)
        self.assertAlmostEqual(fm.loan_payment(100000, 6, 360), 599.55, places=2)
        self.assertEqual(fm.loan_payment(1200, 0, 12), 100)          # no interest: L / n

    def test_amortization_schedule(self):
        rows = fm.amortization_schedule(10000, 6, fm.loan_payment(10000, 6, 12))
        self.assertEqual(len(rows), 12)
        first = rows[0]
        self.assertAlmostEqual(first["interest"], 50.00, places=2)    # 10,000 x 0.5%
        self.assertAlmostEqual(first["principal"], 810.66, places=2)
        self.assertAlmostEqual(first["balance"], 9189.34, places=2)
        self.assertEqual(rows[-1]["balance"], 0)
        # Everything paid = what was borrowed + all the interest.
        paid = sum(row["payment"] for row in rows)
        interest = sum(row["interest"] for row in rows)
        self.assertAlmostEqual(paid, 10000 + interest, places=2)
        self.assertAlmostEqual(interest, 327.97, places=2)

    def test_payment_too_small_to_ever_pay_off(self):
        with self.assertRaises(ValueError):
            fm.amortization_schedule(1000, 12, 10)                     # interest is $10 a month

    def test_line_of_credit_and_equity(self):
        self.assertAlmostEqual(fm.credit_line_interest(12000, 12), 120)
        post_money, sold = fm.equity_terms(250000, 2000000)
        self.assertEqual(post_money, 2250000)
        self.assertAlmostEqual(sold, 11.11, places=2)


class TestNPVAndIRR(unittest.TestCase):

    def test_npv_matches_the_annuity_formula(self):
        rate = fm.monthly_discount_rate(12)
        expected = -1000 + annuity_value(100, rate, 12)
        self.assertAlmostEqual(fm.npv(1000, [100] * 12, 12), expected, places=6)
        self.assertAlmostEqual(expected, 129.15, places=2)

    def test_npv_with_no_discount_and_with_salvage(self):
        self.assertAlmostEqual(fm.npv(1000, [100] * 12, 0), 200)       # just add them up
        # $1,120 in 12 months at 12% a year is worth exactly $1,000 today.
        self.assertAlmostEqual(fm.npv(1000, [0] * 12, 12, salvage=1120), 0, places=6)

    def test_irr_known_answers(self):
        yearly = fm.irr(1000, [100] * 12)
        monthly = (1 + yearly) ** (1 / 12) - 1
        self.assertAlmostEqual(monthly, 0.029229, places=6)
        self.assertAlmostEqual(yearly, 0.4130, places=4)
        self.assertAlmostEqual(fm.npv_at_monthly_rate(1000, [100] * 12, monthly), 0, places=4)
        self.assertAlmostEqual(fm.irr(100, [110]), 1.1 ** 12 - 1, places=6)     # 213.84%
        self.assertAlmostEqual(fm.irr(1000, [0] * 12, salvage=1120), 0.12, places=6)

    def test_irr_not_available(self):
        self.assertIsNone(fm.irr(0, [100] * 3))          # money only comes in: no rate
        self.assertIsNone(fm.irr(100, [-5] * 3))         # money only goes out


class TestPayback(unittest.TestCase):

    def test_payback(self):
        self.assertEqual(fm.payback_months(1000, [100] * 12), 10)
        self.assertIsNone(fm.payback_months(1000, [100] * 9))           # never within its life
        self.assertEqual(fm.payback_months(1000, [333.33, 333.33, 333.34]), 3)
        self.assertEqual(fm.payback_months(0, [0, 0, 700]), 3)          # first month ahead
        self.assertIsNone(fm.payback_months(0, [-100] * 6))             # only costs money


if __name__ == "__main__":
    unittest.main()
