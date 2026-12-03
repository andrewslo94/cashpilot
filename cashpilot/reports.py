"""
Stakeholder reports (Feature 8): one self-contained HTML file per report.

Three audiences:
  owner     "3 things to know", P&L, budget vs actual, cash forecast, open risk
            flags, saved decisions and scenarios
  lender    business overview, revenue and operating cash flow trend, existing
            debt and DSCR, cash cushion, stress tests, and the ability to
            service a proposed loan (if one was saved in the Decision lab)
  investor  "3 things to know", revenue growth, gross margin, burn rate and
            runway, the template's KPIs, top risks, use of funds, and outlook

Every report has the business name, report date, data date range, the
"Prepared with CashPilot" line, the assumptions, and the disclaimer. Sample
businesses are labeled SIMULATED SAMPLE DATA at the top.

"Self-contained" means one file: the CSS (styling) is written inside the page
and the charts are PNG images written as text (see charts.py). The file can
be emailed or opened in any browser with no internet connection.

All text from the data goes through html.escape(), so a name like
"Bob's <Bikes>" shows as written instead of being read as HTML code.
"""

import html
from datetime import date
from pathlib import Path

from cashpilot import charts, decisions, forecast, insights
from cashpilot import profile as profiles
from cashpilot import risk, scenarios, statements, storage
from cashpilot.categorizer import category_types
from cashpilot.statements import month_label
from cashpilot.ui_helpers import format_money, format_pct

AUDIENCES = {"owner": "Owner report", "lender": "Lender report",
             "investor": "Investor / board report"}
DISCLAIMER = ("CashPilot provides decision support based on your data and stated assumptions. "
              "It is not financial, legal, or tax advice. Consult a qualified professional "
              "before major decisions.")
PREPARED_WITH = ("Prepared with CashPilot — figures are cash-basis and based on stated "
                 "assumptions.")
SAMPLE_LABEL = "SIMULATED SAMPLE DATA"
TREND_MONTHS = 12
STANDARD_STRESS = ["revenue_10", "revenue_20", "top_customer", "rates_2"]   # for lenders

# How each level looks in a report (emoji are fine in HTML; CLAUDE.md 15.1, item 7).
BADGES = {"critical": ("⚠ Critical", "critical"), "warning": ("⚠ Warning", "warning"),
          "info": ("ℹ Info", "info"), "good": ("✅ Good", "good"),
          "ok": ("✅ OK", "good"), "fail": ("❌ Not met", "critical")}

STYLE = """
body { font-family: -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color: #1f2933;
       max-width: 960px; margin: 2em auto; padding: 0 1em; line-height: 1.45; }
h1 { margin-bottom: 0.1em; } h2 { border-bottom: 2px solid #d9e2ec; padding-bottom: 0.2em;
     margin-top: 1.8em; }
.subtitle { color: #52606d; margin-top: 0; font-size: 1.1em; }
.sample { background: #fff3c4; border: 2px solid #f0b429; padding: 0.6em 1em;
          font-weight: bold; text-align: center; letter-spacing: 0.05em; }
.prepared { color: #52606d; font-style: italic; }
table { border-collapse: collapse; width: 100%; margin: 0.8em 0; font-size: 0.95em; }
th, td { border: 1px solid #d9e2ec; padding: 0.35em 0.6em; text-align: left;
         vertical-align: top; }
th { background: #f0f4f8; } td.num, th.num { text-align: right; white-space: nowrap; }
.badge { display: inline-block; padding: 0.1em 0.5em; border-radius: 0.8em;
         font-size: 0.85em; white-space: nowrap; }
.badge.critical { background: #ffe3e3; color: #8a041a; }
.badge.warning { background: #fff3c4; color: #8d2b0b; }
.badge.info { background: #e3f8ff; color: #035388; }
.badge.good { background: #e3f9e5; color: #05400a; }
.detail { color: #52606d; font-size: 0.92em; }
img { max-width: 100%; margin: 0.5em 0; }
.disclaimer { margin-top: 2.5em; padding: 1em; background: #f0f4f8; font-size: 0.9em; }
"""


class ReportError(Exception):
    """A report that can't be made yet (the message explains why)."""


# ---------------------------------------------------------------------------
# Small HTML helpers
# ---------------------------------------------------------------------------

def esc(text):
    """Make text safe to put in HTML (& < > and quotes become HTML codes)."""
    return html.escape(str(text))


def badge(level):
    """A small colored label, e.g. "⚠ Warning"."""
    text, css = BADGES[level]
    return f'<span class="badge {css}">{esc(text)}</span>'


def paragraph(text):
    return f"<p>{esc(text)}</p>"


def bullets(items):
    """A bulleted list of plain text items."""
    return "<ul>" + "".join(f"<li>{esc(item)}</li>" for item in items) + "</ul>"


class Markup:
    """A table cell that already holds HTML (like a badge), so it isn't escaped again."""

    def __init__(self, html_text):
        self.html = html_text


def raw(html_text):
    """Mark a table cell as HTML that's already safe (like a badge)."""
    return Markup(html_text)


def table(headers, rows, numeric=()):
    """
    An HTML table. `headers` is a list of column titles, or None for a simple
    two-column "label: value" table. Cells are escaped, except cells made with
    raw() (they already hold HTML). `numeric` lists the columns to right-align.
    """
    head = ""
    if headers:
        titles = "".join(f'<th class="num">{esc(h)}</th>' if i in numeric
                         else f"<th>{esc(h)}</th>" for i, h in enumerate(headers))
        head = f"<tr>{titles}</tr>"
    body = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            content = cell.html if isinstance(cell, Markup) else esc(cell)
            css = ' class="num"' if i in numeric else ""
            cells.append(f"<td{css}>{content}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table>{head}{''.join(body)}</table>"


def image(data_uri, alt):
    """An embedded chart, or nothing if there's no chart."""
    return "" if data_uri is None else f'<img src="{data_uri}" alt="{esc(alt)}">'


def section(title, body):
    return f"<section><h2>{esc(title)}</h2>{body}</section>"


def signed(amount):
    """Money with a + for gains: "+$1,234" or "-$50"."""
    text = format_money(amount)
    return "+" + text if round(amount) > 0 else text


def pct_change(current, previous):
    """ "+12.6%" or "N/A" for the change from previous to current."""
    _difference, pct = statements.change(current, previous)
    return "N/A" if pct is None else f"{pct:+.1f}%"


def runway_text(months):
    return "No limit (cash-flow positive)" if months is None else f"{months:.1f} months"


def short_runway(months):
    """Runway for a table cell: "8.9 mo" or "no limit"."""
    return "no limit" if months is None else f"{months:.1f} mo"


def month_text(found):
    return "Not within the forecast" if found is None else month_label(found["month"])


# ---------------------------------------------------------------------------
# Gathering the numbers (once per report)
# ---------------------------------------------------------------------------

def gather(folder, config=None):
    """
    Load and calculate everything the reports use. Raises ReportError if
    there isn't a complete month of data yet.
    """
    business = profiles.load_profile(folder)
    template = profiles.load_template(business["template_id"])
    types = category_types(template)
    transactions = storage.load_transactions(folder)
    settings = profiles.effective_settings(business, config or storage.load_config())
    complete = statements.complete_months(transactions)
    if not complete:
        raise ReportError("A report needs at least one complete month of transactions. "
                          "Import more data first.")
    month = complete[-1]
    budget = statements.load_budget(folder, types)
    check = risk.run_checks(business, transactions, types, budget, settings)
    open_flags, hidden = risk.apply_reviews(check["flags"], risk.load_reviews(folder))
    result = forecast.build_forecast(business, transactions, types, settings)
    pl = statements.monthly_pl(transactions, types, month)
    dates = [t["date"] for t in transactions]
    good_news = insights.positives(business, transactions, types, budget, settings)
    position = forecast.cash_position(business, transactions, types, settings, month)
    return {
        "folder": Path(folder), "profile": business, "template": template, "types": types,
        "transactions": transactions, "settings": settings, "month": month,
        "complete": complete, "budget": budget, "pl": pl,
        "previous_pl": statements.monthly_pl(transactions, types,
                                             statements.previous_month(month)),
        "forecast": result, "flags": open_flags, "hidden": hidden,
        "unavailable": check["unavailable"],
        "three_things": insights.three_things(open_flags, good_news),
        "trend": statements.trend(transactions, types, complete[-TREND_MONTHS:]),
        "budget_rows": (statements.budget_vs_actual(transactions, types, budget, month,
                                                    settings) if budget else []),
        "kpis": statements.kpis(transactions, types, template, month, settings, position),
        "dscr": risk.debt_service_coverage(transactions, types, result["lookback"],
                                           business["loans"]),
        "decisions": decisions.load_decisions(folder),
        "scenarios": scenarios.load_scenarios(folder),
        "first_date": min(dates), "last_date": max(dates),
    }


# ---------------------------------------------------------------------------
# Sections used by more than one report
# ---------------------------------------------------------------------------

def header(data, audience, today):
    """Title, sample-data banner, and the basic facts every report starts with."""
    business = data["profile"]
    parts = []
    if business.get("is_sample"):
        parts.append(f'<div class="sample">{esc(SAMPLE_LABEL)}</div>')
    parts.append(f"<h1>{esc(business['business_name'])}</h1>")
    parts.append(f'<p class="subtitle">{esc(AUDIENCES[audience])}</p>')
    parts.append(table(None, [
        ["Report date", today.isoformat()],
        ["Data covers", f"{data['first_date']} to {data['last_date']} "
                        f"({len(data['complete'])} complete months)"],
        ["Latest complete month", month_label(data["month"])],
        ["Industry template", data["template"]["name"]],
    ]))
    parts.append(f'<p class="prepared">{esc(PREPARED_WITH)}</p>')
    return "".join(parts)


def three_things_section(data):
    result = data["three_things"]
    items = []
    if result["headline"]:
        items.append(f"<li>{badge('good')} {esc(result['headline'])}</li>")
    for item in result["items"]:
        detail = f'<br><span class="detail">{esc(item["detail"])}</span>' if item["detail"] else ""
        items.append(f"<li>{badge(item['level'])} <strong>{esc(item['text'])}</strong>"
                     f"{detail}</li>")
    return section("3 things to know", "<ol>" + "".join(items) + "</ol>")


def pl_section(data):
    """The latest month's P&L next to the month before, with two charts."""
    pl, before = data["pl"], data["previous_pl"]
    rows = []
    for label, key in (("Revenue", "revenue"), ("Cost of goods sold", "cogs"),
                       ("Gross profit", "gross_profit"),
                       ("Operating expenses", "operating_expenses"),
                       ("Operating income", "operating_income"),
                       ("Debt service (loan payments)", "debt_service"),
                       ("Net cash income", "net_cash_income")):
        rows.append([label, format_money(pl[key]), format_money(before[key]),
                     pct_change(pl[key], before[key])])
    for label, key in (("Gross margin", "gross_margin_pct"), ("Net margin", "net_margin_pct")):
        rows.append([label, format_pct(pl[key]), format_pct(before[key]), ""])
    memo = [["Equipment purchases (capex)", format_money(pl["capex"])],
            ["Owner draws", format_money(pl["owner_draws"])],
            ["Investment & loan money received", format_money(pl["financing_in"])],
            ["Uncategorized money in / out (not in the P&L)",
             f"{format_money(pl['uncategorized_in'])} / {format_money(pl['uncategorized_out'])}"]]
    body = (table(["", month_label(pl["month"]), month_label(before["month"]), "Change"],
                  rows, numeric=(1, 2, 3))
            + "<p><strong>Memo:</strong> cash that moved but isn't operating profit</p>"
            + table(["", month_label(pl["month"])], memo, numeric=(1,))
            + image(charts.revenue_vs_expenses_chart(data["trend"]), "Revenue vs expenses")
            + image(charts.expense_breakdown_chart(pl), "Where the money went"))
    return section(f"Profit & loss: {month_label(pl['month'])} (cash basis)", body)


def budget_section(data):
    if not data["budget_rows"]:
        return section("Budget vs actual", paragraph("No budget has been set yet."))
    rows = []
    for row in data["budget_rows"]:
        if row["status"] == statements.OVER_BUDGET or row["status"] == statements.UNDER_TARGET:
            status = raw(f"{badge('warning')} {esc(row['status'])}")
        else:
            status = row["status"]
        rows.append([row["category"],
                     "-" if row["budget"] is None else format_money(row["budget"]),
                     format_money(row["actual"]),
                     "-" if row["variance"] is None else signed(row["variance"]),
                     "-" if row["variance_pct"] is None else f"{row['variance_pct']:+.1f}%",
                     status])
    body = (table(["Category", "Budget", "Actual", "Variance", "%", "Status"], rows,
                  numeric=(1, 2, 3, 4))
            + image(charts.budget_vs_actual_chart(data["budget_rows"], data["month"]),
                    "Budget vs actual"))
    return section(f"Budget vs actual: {month_label(data['month'])}", body)


def cash_rows(data):
    """Key cash numbers as table rows."""
    result, settings = data["forecast"], data["settings"]
    level = forecast.runway_level(result, settings)
    runway = raw(f"{esc(runway_text(result['runway_months']))} {badge(level)}")
    breach = result["cushion_breach"]
    breach_cell = month_text(breach)
    if breach is not None:
        breach_cell = raw(f"{esc(breach_cell)} {badge(forecast.cushion_level(result))}")
    return [
        ["Current cash", format_money(result["start_cash"])],
        [f"Average net cash flow ({risk.period_text(result['lookback'])})",
         signed(result["average_net_cash_flow"]) + " a month"],
        ["Burn rate", format_money(result["burn_rate"]) + " a month"],
        ["Runway", runway],
        ["Cash cushion", f"{format_money(result['cushion'])} "
                         f"({settings['min_cash_cushion_months']:g} months of operating costs)"],
        ["Cash falls below the cushion", breach_cell],
        ["Cash runs out", month_text(result["zero_cash"])],
        [f"Projected cash in {month_label(result['months'][-1]['month'])}",
         format_money(result["months"][-1]["ending_cash"])],
    ]


def cash_section(data, title="Cash forecast & runway"):
    body = (table(None, cash_rows(data))
            + image(charts.cash_forecast_chart(data["forecast"]), "Cash forecast"))
    return section(title, body)


def flags_section(data, title, urgent_only=False, limit=None):
    """Open risk flags (most serious first) with what was found and what to consider."""
    flags = data["flags"]
    if urgent_only:
        flags = [f for f in flags if f["severity"] in (risk.CRITICAL, risk.WARNING)]
    if limit:
        flags = flags[:limit]
    if not flags:
        body = paragraph("No open flags." if not urgent_only else "No critical or warning flags.")
    else:
        rows = [[raw(badge(f["severity"])), f["area"], raw(f"<strong>{esc(f['title'])}</strong>"
                 f'<br><span class="detail">{esc(f["found"])}</span>'), f["safeguard"]]
                for f in flags]
        body = table(["Severity", "Area", "What was found", "What to consider"], rows)
    notes = []
    if data["hidden"]:
        notes.append(f"{data['hidden']} flag(s) the owner reviewed as OK or dismissed are not "
                     "shown.")
    notes += [f"Not checked: {note}" for note in data["unavailable"]]
    return section(title, body + (bullets(notes) if notes else ""))


def decisions_section(data, title="Saved decisions"):
    if not data["decisions"]:
        return section(title, paragraph("No decisions have been saved in the Decision lab."))
    parts = []
    for record in data["decisions"]:
        parts.append(f"<h3>{esc(record['title'])}</h3>"
                     f'<p class="detail">Saved on {esc(record["saved_on"])}</p>')
        if record["type"] == "capital":
            rows = []
            for option in record["options"]:
                irr = option["irr_pct"]
                rows.append([option["name"], format_money(option["npv"]),
                             "N/A" if irr is None else ("over 1,000%" if irr > 1000
                                                        else f"{irr:.1f}%"),
                             "N/A" if option["payback_months"] is None
                             else f"{option['payback_months']} months",
                             raw(badge("ok") if option["meets_all"] else badge("fail"))])
            parts.append(table(["Option", "NPV", "IRR", "Payback", "Your criteria"], rows,
                               numeric=(1, 2, 3)))
            parts.append(paragraph(record["ranking_note"]))
        else:
            parts.append(bullets(f"{option['name']}: {option['summary']}"
                                 for option in record["options"]))
    return section(title, "".join(parts))


def scenario_rows(results):
    """Table rows comparing scenario results with the current pace."""
    rows = []
    for result in results:
        before, after = result["baseline"], result["scenario"]
        rows.append([result["name"],
                     f"{signed(before['net_cash_flow'])} → {signed(after['net_cash_flow'])}",
                     f"{short_runway(before['runway_months'])} → "
                     f"{short_runway(after['runway_months'])}",
                     month_text(after["cushion_breach"]), month_text(after["zero_cash"]),
                     "No debt" if after["dscr"] is None else f"{after['dscr']:.2f}"])
    return rows


SCENARIO_HEADERS = ["Scenario", "Net cash flow / month", "Runway", "Below cushion",
                    "Cash runs out", "DSCR"]


def saved_scenarios_section(data, title="Saved what-if scenarios"):
    if not data["scenarios"]:
        return section(title, paragraph("No what-if scenarios have been saved."))
    body = (table(SCENARIO_HEADERS, scenario_rows(data["scenarios"]))
            + bullets(record["summary"] for record in data["scenarios"]))
    return section(title, body)


def assumptions_section(data):
    lines = [
        "Cash basis: money is counted when it went in or out of the bank. Transfers between "
        "the business's own accounts are left out.",
        f"Monthly figures are for {month_label(data['month'])}, the latest complete month in "
        f"the data ({data['first_date']} to {data['last_date']}).",
        "Uncategorized transactions are not in the P&L until they are sorted.",
    ] + data["forecast"]["assumptions"]
    if data["decisions"] or data["scenarios"]:
        lines.append("Saved decisions and scenarios are shown as they were on the date they "
                     "were saved.")
    return section("Assumptions", bullets(lines))


def footer():
    return (f'<div class="disclaimer"><p>{esc(PREPARED_WITH)}</p>'
            f"<p><strong>Disclaimer:</strong> {esc(DISCLAIMER)}</p></div>")


# ---------------------------------------------------------------------------
# Lender sections
# ---------------------------------------------------------------------------

def overview_section(data):
    result = data["forecast"]
    rows = [["Business", data["profile"]["business_name"]],
            ["Industry", data["template"]["name"]],
            ["Bank data", f"{data['first_date']} to {data['last_date']}"],
            ["Average monthly revenue", f"{format_money(result['revenue_baseline'])} "
                                        f"({risk.period_text(result['lookback'])})"],
            ["Current cash", format_money(result["start_cash"])],
            ["Existing loans", str(len(data["profile"]["loans"]))]]
    return section("Business overview", table(None, rows))


def lender_trend_section(data):
    rows = []
    for row in data["trend"]:
        pl = statements.monthly_pl(data["transactions"], data["types"], row["month"])
        rows.append([month_label(row["month"]), format_money(pl["revenue"]),
                     format_money(pl["operating_income"]), format_money(pl["net_cash_income"])])
    body = (paragraph("Operating income is revenue minus cost of goods and operating expenses "
                      "(cash basis, before loan payments).")
            + table(["Month", "Revenue", "Operating income", "Net cash income"], rows,
                    numeric=(1, 2, 3))
            + image(charts.revenue_vs_expenses_chart(data["trend"]), "Revenue vs expenses"))
    return section("Revenue & operating cash flow", body)


def debt_section(data):
    loans = data["profile"]["loans"]
    if loans:
        rows = [[loan["name"], format_money(loan["balance"]), f"{loan['annual_rate_pct']:g}%",
                 format_money(loan["monthly_payment"], cents=True),
                 str(loan["remaining_months"]), "Variable" if loan["is_variable"] else "Fixed"]
                for loan in loans]
        body = table(["Loan", "Balance", "Rate", "Monthly payment", "Months left", "Rate type"],
                     rows, numeric=(1, 2, 3, 4))
    else:
        body = paragraph("No existing loans are recorded.")
    dscr, income, debt = data["dscr"]
    minimum = data["settings"]["min_dscr"]
    if dscr is None:
        body += paragraph("Debt service coverage (DSCR): No debt.")
    else:
        level = "good" if dscr >= minimum else ("critical" if dscr < 1.0 else "warning")
        body += (f"<p>Debt service coverage (DSCR): <strong>{dscr:.2f}</strong> {badge(level)} "
                 f"&mdash; average operating income of {esc(format_money(income))} a month "
                 f"covers loan payments of {esc(format_money(debt))} a month (minimum "
                 f"{minimum:g}).</p>")
    return section("Existing debt & coverage", body)


def standard_stress_results(data):
    """The standard lender stress tests. Returns (results, notes about any that can't run)."""
    base = scenarios.baseline(data["profile"], data["transactions"], data["types"],
                              data["settings"])
    proposed = scenarios.latest_proposed_loan(data["decisions"])
    results, notes = [], []
    for key in STANDARD_STRESS:
        try:
            adjustments = scenarios.preset(key, base)
        except scenarios.ScenarioError as error:
            notes.append(f"{scenarios.PRESETS[key]}: {error.problems[0]}")
            continue
        result = scenarios.run_scenario(base, adjustments, proposed)
        if key == "rates_2" and result["monthly_change"] == 0:
            notes += result["notes"]
            continue
        results.append(result)
    return results, notes


def stress_section(data):
    results, notes = standard_stress_results(data)
    body = (paragraph("How standard shocks would change cash flow, runway, and debt coverage.")
            + table(SCENARIO_HEADERS, scenario_rows(results))
            + (bullets(notes) if notes else ""))
    return section("Stress tests", body) + saved_scenarios_section(data)


def proposed_loan_section(data):
    proposed = scenarios.latest_proposed_loan(data["decisions"])
    title = "Ability to service a proposed loan"
    if proposed is None:
        return section(title, paragraph("No proposed loan has been saved. Save a funding "
                                        "comparison in the Decision lab to include one."))
    start = decisions.starting_point(data["profile"], data["transactions"], data["types"],
                                     data["settings"])
    loan = decisions.loan_funding(proposed["amount"], proposed["annual_rate_pct"],
                                  proposed["months"], start, data["settings"])
    rows = [["Amount", format_money(loan["amount"])],
            ["Rate and term", f"{loan['annual_rate_pct']:g}% for {loan['months']} months"],
            ["Monthly payment", format_money(loan["monthly_cost"], cents=True)],
            ["Total interest", format_money(loan["total_interest"])],
            ["DSCR with this loan", f"{loan['dscr_after']:.2f}"],
            ["Runway with this loan", runway_text(loan["runway_months"])]]
    rows += [[check["label"], raw(f"{badge('ok' if check['passed'] else 'fail')} "
                                  f"{esc(check['detail'])}")] for check in loan["checks"]]
    return section(title, table(None, rows) + paragraph(loan["summary"]))


# ---------------------------------------------------------------------------
# Investor sections
# ---------------------------------------------------------------------------

def growth_section(data):
    pl, before = data["pl"], data["previous_pl"]
    complete = data["complete"]
    rows = [["Revenue this month", f"{format_money(pl['revenue'])} ({month_label(pl['month'])})"],
            ["Change vs last month", pct_change(pl["revenue"], before["revenue"])]]
    if len(complete) >= 6:
        recent = complete[-3:]
        prior = complete[-6:-3]
        recent_total = sum(statements.monthly_pl(data["transactions"], data["types"], m)["revenue"]
                           for m in recent)
        prior_total = sum(statements.monthly_pl(data["transactions"], data["types"], m)["revenue"]
                          for m in prior)
        rows.append([f"Trailing 3 months ({risk.period_text(recent)})",
                     f"{format_money(recent_total)} ({pct_change(recent_total, prior_total)} vs "
                     f"the 3 months before)"])
    else:
        rows.append(["Trailing 3 months", "Needs 6 complete months of data"])
    margins = [[month_label(row["month"]),
                format_pct(statements.monthly_pl(data["transactions"], data["types"],
                                                 row["month"])["gross_margin_pct"])]
               for row in data["trend"][-3:]]
    body = (table(None, rows) + "<h3>Gross margin</h3>"
            + table(["Month", "Gross margin"], margins, numeric=(1,))
            + paragraph(f"Target gross margin: {data['profile']['target_gross_margin_pct']:g}%.")
            + image(charts.revenue_vs_expenses_chart(data["trend"]), "Revenue vs expenses"))
    return section("Revenue growth & gross margin", body)


def kpi_section(data):
    rows = []
    for kpi in data["kpis"]:
        if kpi["value"] is None:
            value = "N/A"
        elif kpi["unit"] == "$":
            value = format_money(kpi["value"])
        elif kpi["unit"] == "months":
            value = f"{kpi['value']:.1f} months"
        else:
            value = format_pct(kpi["value"])
        rows.append([kpi["label"], value, kpi["note"] or kpi["description"]])
    return section(f"Key metrics ({data['template']['name']})",
                   table(["Metric", "Value", "Notes"], rows, numeric=(1,)))


def use_of_funds_section(data):
    funding = [record for record in data["decisions"] if record["type"] == "funding"]
    capital = [record for record in data["decisions"] if record["type"] == "capital"]
    if not funding and not capital:
        return section("Use of funds", paragraph("No funding or investment decisions have been "
                                                 "saved in the Decision lab."))
    return decisions_section(data, title="Use of funds (saved in the Decision lab)")


# ---------------------------------------------------------------------------
# Building and saving reports
# ---------------------------------------------------------------------------

def build_report(folder, audience, today=None, config=None):
    """Return a report as one HTML page (text). Raises ReportError or ValueError."""
    if audience not in AUDIENCES:
        raise ValueError(f"Unknown report audience: {audience}")
    today = today or date.today()
    data = gather(folder, config)
    if audience == "owner":
        sections = [three_things_section(data), pl_section(data), budget_section(data),
                    cash_section(data), flags_section(data, "Open risk flags"),
                    decisions_section(data), saved_scenarios_section(data)]
    elif audience == "lender":
        sections = [overview_section(data), lender_trend_section(data), debt_section(data),
                    cash_section(data, "Cash cushion & runway"), stress_section(data),
                    proposed_loan_section(data)]
    else:
        sections = [three_things_section(data), growth_section(data),
                    cash_section(data, "Burn rate, runway & outlook"), kpi_section(data),
                    flags_section(data, "Top risks", urgent_only=True, limit=5),
                    use_of_funds_section(data)]
    title = f"{data['profile']['business_name']} - {AUDIENCES[audience]} - {today.isoformat()}"
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{esc(title)}</title><style>{STYLE}</style></head><body>"
            + header(data, audience, today) + "".join(sections) + assumptions_section(data)
            + footer() + "</body></html>\n")


def report_path(folder, audience, today):
    """Where a report is saved: businesses/<slug>/reports/<YYYY-MM-DD>_<audience>.html."""
    return Path(folder) / storage.REPORTS_FOLDER / f"{today.isoformat()}_{audience}.html"


def generate_report(folder, audience, today=None, config=None):
    """
    Build a report, save it in the business's reports folder (replacing one
    made the same day), and record it in the audit log. Returns the file path.
    """
    today = today or date.today()
    page = build_report(folder, audience, today, config)
    path = report_path(folder, audience, today)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(page, encoding="utf-8")
    except OSError as error:
        raise storage.StorageError(f"Couldn't save the report: {error.strerror}.") from error
    storage.append_audit(folder, "report_generated",
                         f"{AUDIENCES[audience]} saved as {storage.REPORTS_FOLDER}/{path.name}")
    return path
