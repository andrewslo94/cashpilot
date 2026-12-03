# Planted Issues in the Sample Data

**SIMULATED SAMPLE DATA.** All businesses, people, and transactions are fictional. They were
created by `scripts/generate_sample_data.py` with fixed random seeds, so running it again
produces identical files.

This document lists every problem deliberately planted in the sample data and the flag
CashPilot is expected to raise for each one. It also lists the healthy results that should
**not** be flagged, so we can check that CashPilot doesn't raise false alarms.

- `tests/test_sample_data.py` checks that every planted issue below is really in the data.
- `tests/test_statements.py` (Step 6) and `tests/test_forecast.py` (Step 7) check that CashPilot
  calculates the numbers below. Later steps add tests for the flags: risk checks in Step 8 and
  stress tests in Step 10.

**How to read the numbers**
- The "latest month" is **November 2026**. All sample data ends on 2026-11-30.
- The "lookback" is the last 3 complete months: **Sep, Oct, Nov 2026**.
- Exact monthly totals for every business are in `expected_totals.json` (the answer key).
- Some numbers marked "about" depend on formulas built in later steps. Those steps will confirm
  them.

---

## 1. Riverbend Coffee Co. (template: coffee shop)

| Fact | Value |
|---|---|
| Data | 1,315 transactions, 2025-06-01 to 2026-11-30 (18 months) |
| Opening cash | $110,000.00 as of 2025-05-31 |
| Ending cash | $154,838.12 |
| Loan | Espresso equipment loan: $27,746.25 balance, 7.5%, $1,202.28/month, 25 months left |
| Story | Healthy, seasonal coffee shop (busier in fall and winter). In November 2026 the espresso machine broke (Nov 6-15). The shop sold only drip coffee and pastries until a $3,480 repair on Nov 16, while ingredient orders kept arriving. |

### Planted issues

| # | Issue | Where in the data | Expected flag |
|---|---|---|---|
| R1 | Duplicate supplier payment | `SYSCO FOODS INV 88213`, -$1,842.50, paid on **2026-10-13** and again on **2026-10-14** | **Possible duplicate payment**: warning, Internal Control |
| R2 | Spending spike | Repairs & Maintenance: **$3,480.00** in Nov 2026 vs a 3-month average (Aug-Oct) of **$120.00** | **Spending spike**: warning |
| R3 | Low-margin month | Nov 2026 gross margin **57.7%** vs target 65%. Every other month is at or above 65% (the next lowest is Oct 2026 at 65.9%). | **Gross margin below target**: warning |
| R4 | Uncategorizable descriptions | 6 rows in Sep-Nov 2026 that no rule matches: `AMZN MKTP US*2K41L0`, `AMZN MKTP US*7Y2PQ1`, `AMZN MKTP US*9M3XA2`, `CHECK 1047`, `VENMO PAYMENT 1029384756` (money out, $763.50 total) and `MOBILE CHECK DEPOSIT` (+$480.00) | Appear on the **Review uncategorized** screen, with the three AMZN rows grouped together. **No** uncategorized-spending flag, because they are only 0.48% of Sep-Nov outflows (threshold 5%). |
| R5 | Large payment | `EQUIPMENT PURCHASE - NORTHWEST RESTAURANT SUPPLY`, **-$6,250.00** on 2026-09-22 | **Large payment**: info, Internal Control ("confirm this was approved") |

### Expected side effects of the planted issues

| Check | Result | Flag |
|---|---|---|
| Revenue vs last month | Nov $41,138.00 vs Oct $58,644.01 (**-29.9%**) | Shown on the dashboard's revenue line (the "3 things to know" lead with the flags) |
| Net margin | Nov **-16.6%** (negative) | **Net margin below target**: warning (warning because negative) |
| Budget overrun | Repairs & Maintenance: $3,480.00 vs $250 budget (+1,292%) | **Budget overrun**: warning |
| Revenue vs budget | Card Sales $34,578.10 vs $48,000 (-28.0%); Delivery App Sales $1,828.12 vs $2,500 (-26.9%) | Status **Under target** in budget vs actual. Cash Deposits (-2.7%) stays On track. |

### Should NOT be flagged (healthy)

| Check | Value | Why no flag |
|---|---|---|
| Runway | Average net cash flow (Sep-Nov) -$2,382.12/month, so runway is **65.0 months** (confirmed in Step 7) | Above the 6-month warning level |
| Cash cushion | Cushion 2 x $45,536.12 = $91,072.24; cash $154,838.12; projected cash in Nov 2027 $151,252.72 | Cash stays above the cushion in all 12 forecast months (confirmed in Step 7). The projection leaves out September's one-time $6,250 equipment purchase, so it falls more slowly (about $299/month) than the burn rate. |
| Customer concentration | Top named customer DoorDash = 4.9% of revenue | Below 25%. Card deposits have no counterparty because they combine many walk-in customers. |
| Vendor concentration | Top vendor Sysco = 34.3% of COGS | Below 40% |
| Debt coverage (DSCR) | About 4.2 | Above 1.25 |
| Critical flags | None | Riverbend is the "healthy" sample |

**Dashboard "3 things to know" (Step 8):** 1. Net margin below target in Nov 2026, 2. Spending
spike: Repairs & Maintenance, 3. Gross margin below target in Nov 2026. The Repairs budget
overrun is left out because the spike already covers Repairs.

---

## 2. Nimbus Labs (template: SaaS startup)

| Fact | Value |
|---|---|
| Data | 601 transactions, 2025-12-01 to 2026-11-30 (12 months) |
| Opening cash | $160,000.00 as of 2025-11-30 |
| Ending cash | $314,200.72 |
| Seed round | +$900,000.00 on 2026-01-20 (`WIRE IN - SEED ROUND - HARBORLIGHT VENTURES`). Categorized as **financing**: it counts toward cash, not revenue. |
| Story | Early-stage SaaS. Subscription revenue grows about 9% a month (Stripe pays out daily), but payroll for 9 people and cloud costs mean it burns about $62,000 a month. In November 2026 the AWS bill jumped to $9,640.00 (from $6,453.40 in October). |

### Planted issues

| # | Issue | Where in the data | Expected flag |
|---|---|---|---|
| N1 | Runway under 6 months | Average net cash flow (Sep-Nov, excluding financing) **-$62,325.77/month**; cash $314,200.72, so runway is **5.0 months** | **Low runway**: warning (under 6 months, not under 3) |
| N2 | Budget overrun in cloud hosting | Cloud Hosting: **$10,863.62** in Nov 2026 vs **$8,000** budget (**+35.8%**) | **Budget overrun**: warning |

### Expected side effects of the planted issues

| Check | Result | Flag |
|---|---|---|
| Spending spike | Cloud Hosting Nov $10,863.62 vs Aug-Oct average $7,429.43 (146%) | **Spending spike**: warning |
| Cash cushion | Cushion 2 x $90,325.74 = $180,651.48. Projected cash falls below it in **Feb 2027** (month 3 of the forecast, $127,223.42) and below $0 in **May 2027** (confirmed in Step 7) | **Cash cushion breach**: warning (month 3 is outside the 2-month critical window) |
| Gross margin | Nov **60.3%** vs target 75% | **Gross margin below target**: warning |
| Net margin | Nov **-198.7%** | **Net margin below target**: warning (negative) |
| Vendor concentration | AWS = 74.0% of COGS | **Vendor concentration**: info |
| Large payments | AWS bills over $5,000: $6,258.31 (Sep 3), $6,453.40 (Oct 3), $9,640.00 (Nov 3) | **Large payment**: info |
| Debt coverage | No loans | DSCR shows "No debt" |
| Customer concentration | Stripe payouts have no counterparty | Not available. The "largest customer leaves" stress test should explain why. |
| Positive highlight | Revenue Nov $31,081.10, **+12.6%** vs Oct; 11.0% above budget | Found as good news. +12.6% shows on the dashboard's revenue line. Not in the "3 things to know", which lead with Nimbus's warnings. |

**Dashboard "3 things to know" (Step 8):** 1. Low runway (about 5.0 months), 2. Net margin
below target in Nov 2026, 3. Cash falls below your safety cushion in Feb 2027.

**Decision Lab test (TESTING.md scenario 2):** compare a $250,000 loan with a $250,000 equity
raise at a $2,000,000 pre-money valuation. Because Nimbus loses money every month, a loan
should fail the debt-coverage criteria. Equity means 11.1% dilution ($250,000 / $2,250,000).
Confirmed in Step 9 with a 9%, 60-month loan:
- The loan costs $5,189.59 a month ($61,375 of interest) and DSCR becomes -12.01, so it does
  **not** meet the criteria. Runway would be 8.4 months.
- Equity sells 11.1% (post-money $2,250,000) and runway becomes 9.1 months.
- A line of credit at 12% costs $2,500 a month in interest (DSCR -24.93).

---

## 3. Brightpath Agency (template: service agency)

| Fact | Value |
|---|---|
| Data | 357 transactions, 2025-12-01 to 2026-11-30 (12 months) |
| Opening cash | $72,000.00 as of 2025-11-30 |
| Ending cash | $170,739.86 |
| Story | Profitable marketing agency with four monthly retainer clients and two project invoices a month. One client, Lumen Health Partners, pays a $27,000 monthly retainer. |

### Planted issue

| # | Issue | Where in the data | Expected flag |
|---|---|---|---|
| B1 | Customer concentration over 40% | Lumen Health Partners = **44.8%** of Sep-Nov revenue | **Customer concentration**: critical (over 40%) |

### Should NOT be flagged (healthy)

| Check | Value |
|---|---|
| Cash flow | Positive: average +$7,723.13/month (Sep-Nov), so no runway limit |
| Cash cushion | 2 x $48,010.21 = $96,020.41; cash $170,739.86; projected cash stays above it (confirmed in Step 7) |
| Margins (Nov) | Gross 83.3% (target 50%); net 27.0% (target 15%) |
| Budget | No category over budget; Client Revenue $62,050.00 vs $58,000 (+7.0%) |
| Spikes | None |
| Vendor concentration | Top vendor 35.8% of COGS (below 40%) |
| Large payments | None over $5,000 in Sep-Nov |
| Debt | No loans |

**Dashboard "3 things to know" (Step 8):** 1. [CRITICAL] One customer is 44.8% of revenue:
Lumen Health Partners, then two pieces of good news: gross margin 83.3% meets the 50% target,
and cash-flow positive (+$7,723 a month).

**Stress test (TESTING.md scenario 2):** "Largest customer leaves" removes Lumen's $27,000 a
month. Confirmed in Step 10: average net cash flow drops from +$7,723.13 to **-$19,276.87** a
month, so runway goes from no limit to **8.9 months**. Projected cash falls below the cushion in
**Mar 2027** and runs out in **Aug 2027**. For Nimbus, the same scenario is **unavailable**
(Stripe deposits have no customer names), and the screen explains why (TESTING.md scenario 3).

---

## 4. malformed_transactions.csv (importer test file)

The header ` Date ,Description, AMOUNT ,Counterparty` has extra spaces and mixed capitals on
purpose. CashPilot should still recognize the columns.

| Line | Row | Problem | Expected result |
|---|---|---|---|
| 2 | `2026-11-02, SQUARE DEPOSIT, 1523.40` | None | Imported |
| 3 | `2026-11-03, SYSCO FOODS INV 55120, (blank)` | Missing amount | Skipped, listed in the import report |
| 4 | `2026-11-04, GUSTO PAYROLL, abc` | Non-numeric amount | Skipped, listed in the import report |
| 5 | `2026-13-45, PG&E UTILITY BILL, -612.33` | Invalid date | Skipped, listed in the import report |
| 6 | `2026-11-06, (blank), -45.00` | Blank description | Skipped, listed in the import report |
| 7 | `2026-11-07, MONTHLY MAINTENANCE FEE, 0.00` | Zero amount | Skipped, listed in the import report |
| 8 | `11/08/2026, CASH DEPOSIT, 980.00` | None (MM/DD/YYYY date format) | Imported |
| 9 | `2026-11-02, SQUARE DEPOSIT, 1523.40` | Exact duplicate of line 2 | Skipped and counted as a duplicate |
| 10 | `2026-11-10, BLUE BOTTLE ROASTERS WHOLESALE, -1210.00` | None | Imported |
| 11 | `2026-11-12, RENT - MILLRACE PROPERTIES LLC, -4800.00` | None | Imported |
| 12 | `2026-11-13, GUSTO PAYROLL, -8150.25` | None | Imported |

**Expected import summary:**
- 11 rows read, 5 imported, 6 skipped (1 missing amount, 1 non-numeric amount, 1 invalid date,
  1 blank description, 1 zero amount, 1 duplicate).
- Date range 2026-11-02 to 2026-11-13.
- Total in **$2,503.40**, total out **$14,160.25**.
- The program must not crash.
