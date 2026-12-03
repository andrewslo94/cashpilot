"""
Charts for the stakeholder reports (Feature 8), drawn with seaborn.

Each function takes numbers CashPilot has already calculated and returns the
chart as a "data URI": the PNG image written as text
("data:image/png;base64,...") that can go straight into an HTML <img> tag.
That keeps each report a single file with no separate image files.
A function returns None when there's nothing to draw (for example, no budget).

How a chart is made here:
  1. Put the numbers in a pandas DataFrame (a table with named columns),
     which is the format seaborn expects.
  2. Draw it with seaborn on a matplotlib figure, add a title and axis labels,
     and show the money axis in dollars.
  3. Save the figure as PNG into memory and encode it with base64 (a way of
     writing any bytes as plain text).

Every chart has a title, axis labels, readable fonts, and dollar formatting
(spec section 3, Feature 8). Colors use seaborn's colorblind-friendly palette.
"""

import base64
import io

import matplotlib

matplotlib.use("Agg")    # draw to images only; never try to open a window
import matplotlib.pyplot as plt                     # noqa: E402  (must come after use())
import pandas as pd                                 # noqa: E402
import seaborn as sns                               # noqa: E402
from matplotlib.ticker import FuncFormatter         # noqa: E402

from cashpilot.statements import month_label       # noqa: E402

MAX_BARS = 12            # categories shown in one bar chart (the biggest ones)


def dollars(value, _position=None):
    """
    Short dollar labels for chart axes: 500 -> "$500", 1500 -> "$1.5K",
    25000 -> "$25K", 2000000 -> "$2M", -3000 -> "-$3K".
    (_position is required by matplotlib's formatter but not used.)
    """
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        text = f"{value / 1_000_000:.1f}M"
    elif value >= 10_000:
        text = f"{value / 1_000:.0f}K"
    elif value >= 1_000:
        text = f"{value / 1_000:.1f}K"
    else:
        text = f"{value:.0f}"
    return f"{sign}${text.replace('.0M', 'M').replace('.0K', 'K')}"


def new_figure(width=8, height=4.5):
    """Start a chart with CashPilot's style. Returns (figure, axes)."""
    sns.set_theme(style="whitegrid", palette="colorblind", font_scale=1.0)
    return plt.subplots(figsize=(width, height))


def to_data_uri(figure):
    """Save a finished figure as PNG text for an <img> tag, and free its memory."""
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=100, bbox_inches="tight")
    plt.close(figure)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def revenue_vs_expenses_chart(trend_rows):
    """
    Grouped bars of revenue and expenses for each month (rows from
    statements.trend). Returns a data URI, or None if there are no months.
    """
    if not trend_rows:
        return None
    rows = []
    for row in trend_rows:
        rows.append({"Month": month_label(row["month"]), "Kind": "Revenue",
                     "Dollars": row["revenue"]})
        rows.append({"Month": month_label(row["month"]), "Kind": "Expenses",
                     "Dollars": row["expenses"]})
    table = pd.DataFrame(rows)
    figure, axes = new_figure(9, 4.5)
    sns.barplot(data=table, x="Month", y="Dollars", hue="Kind", ax=axes)
    axes.set_title("Revenue vs expenses by month")
    axes.set_xlabel("Month")
    axes.set_ylabel("Dollars")
    axes.yaxis.set_major_formatter(FuncFormatter(dollars))
    axes.tick_params(axis="x", rotation=45)
    axes.legend(title="")
    return to_data_uri(figure)


def cash_forecast_chart(forecast_result):
    """
    A line of projected cash for each forecast month (from forecast.build_forecast),
    starting from today's cash, with the cash cushion as a dashed line.
    """
    if forecast_result is None:
        return None
    rows = [{"Month": "Now", "Cash": forecast_result["start_cash"]}]
    for row in forecast_result["months"]:
        rows.append({"Month": month_label(row["month"]), "Cash": row["ending_cash"]})
    table = pd.DataFrame(rows)
    figure, axes = new_figure(9, 4.5)
    sns.lineplot(data=table, x="Month", y="Cash", marker="o", ax=axes, label="Projected cash")
    axes.axhline(forecast_result["cushion"], linestyle="--", color="darkorange",
                 label=f"Cash cushion ({dollars(forecast_result['cushion'])})")
    if table["Cash"].min() < 0:
        axes.axhline(0, color="firebrick", linewidth=1, label="$0")
    axes.set_title(f"Cash forecast (next {len(forecast_result['months'])} months)")
    axes.set_xlabel("Month")
    axes.set_ylabel("Cash at the end of the month")
    axes.yaxis.set_major_formatter(FuncFormatter(dollars))
    axes.tick_params(axis="x", rotation=45)
    axes.legend()
    return to_data_uri(figure)


def expense_breakdown_chart(pl):
    """
    Horizontal bars of the month's costs by category (cost of goods and
    operating expenses from statements.monthly_pl), biggest first.
    """
    costs = dict(pl["cogs_lines"])
    costs.update(pl["operating_expense_lines"])
    costs = {category: amount for category, amount in costs.items() if amount > 0}
    if not costs:
        return None
    biggest = sorted(costs.items(), key=lambda item: -item[1])[:MAX_BARS]
    table = pd.DataFrame(biggest, columns=["Category", "Dollars"])
    figure, axes = new_figure(8, 0.45 * len(biggest) + 1.5)
    sns.barplot(data=table, x="Dollars", y="Category", ax=axes, color=sns.color_palette()[0])
    axes.set_title(f"Where the money went ({month_label(pl['month'])})")
    axes.set_xlabel("Dollars")
    axes.set_ylabel("")
    axes.xaxis.set_major_formatter(FuncFormatter(dollars))
    return to_data_uri(figure)


def budget_vs_actual_chart(budget_rows, month):
    """
    Grouped horizontal bars of budget and actual for each budgeted category
    (rows from statements.budget_vs_actual). None if nothing is budgeted.
    """
    budgeted = [row for row in budget_rows if row["budget"] is not None]
    if not budgeted:
        return None
    budgeted = sorted(budgeted, key=lambda row: -max(row["budget"], row["actual"]))[:MAX_BARS]
    rows = []
    for row in budgeted:
        rows.append({"Category": row["category"], "Kind": "Budget", "Dollars": row["budget"]})
        rows.append({"Category": row["category"], "Kind": "Actual", "Dollars": row["actual"]})
    table = pd.DataFrame(rows)
    figure, axes = new_figure(8, 0.55 * len(budgeted) + 1.5)
    sns.barplot(data=table, x="Dollars", y="Category", hue="Kind", ax=axes)
    axes.set_title(f"Budget vs actual ({month_label(month)})")
    axes.set_xlabel("Dollars")
    axes.set_ylabel("")
    axes.xaxis.set_major_formatter(FuncFormatter(dollars))
    axes.legend(title="")
    return to_data_uri(figure)
