"""
"3 things to know" (spec section 6.10): the few items an owner should see
first, so they don't have to read every number (the Brain Fry principle).

How the 3 items are chosen:
  1. Collect the open flags (from risk.py) and the good news ("positives").
  2. Rank flags: critical, then warning, then info; biggest dollar amount
     first within each. Only one item per subject, so two flags about the same
     category (say, a spike and a budget overrun in Repairs) don't both appear.
  3. If there is anything critical or a warning: show the top 3 flags, and
     fill any empty places with positives.
     Otherwise: say "No urgent issues." and show the top positives, then any
     info flags.

Each item is a dictionary with: level ("critical", "warning", "info", or
"good"), text (one line), and detail (the flag's numbers, or None).

This file also builds the windowed app's home screen (Step 14a):
  - health_cards(): four traffic-light cards that answer an owner's
    questions ("Will I run out of cash?", "Am I making money?", ...) in plain
    sentences, each with a page to open next.
  - next_steps(): a short to-do list for the monthly routine (import, sort,
    review, budget, share).
and the windowed app's Monthly check-in (Step 20a):
  - check_in(): the routine's seven steps, each marked done, to do, look,
    optional, or waiting, worked out from the data alone.
"""

from datetime import date, timedelta

from cashpilot import categorizer, forecast, risk, statements
from cashpilot.statements import month_label

ITEM_COUNT = 3
NO_URGENT_ISSUES = "No urgent issues."

# Card levels, most serious first. "none" means there isn't enough data yet.
GOOD = "good"
NONE = "none"
CARD_LEVELS = [risk.CRITICAL, risk.WARNING, risk.INFO, GOOD, NONE]

NEXT_STEP_COUNT = 3       # show only a few next steps (the Brain Fry principle)
STALE_DATA_DAYS = 31      # data older than this suggests importing the latest bank file


def positives(profile, transactions, types, budget, settings):
    """
    Good news from the latest complete month and the lookback months, biggest
    first. Each is {"text": ..., "amount": dollar size used for ranking}.
    """
    month = statements.latest_complete_month(transactions)
    if month is None:
        return []
    label = month_label(month)
    pl = statements.monthly_pl(transactions, types, month)
    before = statements.monthly_pl(transactions, types, statements.previous_month(month))
    found = []

    if before["revenue"] > 0 and pl["revenue"] > before["revenue"]:
        growth = (pl["revenue"] - before["revenue"]) / before["revenue"] * 100
        found.append({"text": f"Revenue up {growth:.1f}% in {label} vs "
                              f"{month_label(before['month'])} "
                              f"({risk.money(pl['revenue'])} vs {risk.money(before['revenue'])}).",
                      "amount": pl["revenue"] - before["revenue"]})

    result = forecast.build_forecast(profile, transactions, types, settings)
    if result is not None and result["average_net_cash_flow"] > 0:
        found.append({"text": f"Cash-flow positive: on average "
                              f"{risk.money(result['average_net_cash_flow'])} more came in "
                              f"than went out each month ({risk.period_text(result['lookback'])}).",
                      "amount": result["average_net_cash_flow"]})

    for label_text, margin_key, target_key in (
            ("Gross margin", "gross_margin_pct", "target_gross_margin_pct"),
            ("Net margin", "net_margin_pct", "target_net_margin_pct")):
        margin, target = pl[margin_key], profile[target_key]
        if margin is not None and margin >= target:
            found.append({"text": f"{label_text} of {margin:.1f}% in {label} meets your "
                                  f"{target:g}% target.",
                          "amount": pl["revenue"] * (margin - target) / 100})

    if budget:
        rows = statements.budget_vs_actual(transactions, types, budget, month, settings)
        budgeted_revenue = [row for row in rows
                            if row["type"] == "revenue" and row["budget"] is not None]
        planned = sum(row["budget"] for row in budgeted_revenue)
        actual = sum(row["actual"] for row in budgeted_revenue)
        if planned > 0 and actual > planned:
            found.append({"text": f"Revenue was {(actual - planned) / planned * 100:.1f}% above "
                                  f"budget in {label}.",
                          "amount": actual - planned})
        if not any(row["status"] == statements.OVER_BUDGET for row in rows):
            found.append({"text": f"Every spending category was within budget in {label}.",
                          "amount": 0.0})
    return sorted(found, key=lambda item: -item["amount"])


def flag_item(flag):
    """Turn a flag into a "3 things to know" item."""
    return {"level": flag["severity"], "text": flag["title"], "detail": flag["found"]}


def positive_item(positive):
    """Turn a positive into a "3 things to know" item."""
    return {"level": "good", "text": positive["text"], "detail": None}


def three_things(open_flags, positive_list, count=ITEM_COUNT):
    """
    Choose the items to show first (rules at the top of this file).
    Returns {"headline": "No urgent issues." or None, "items": [...]}.
    """
    distinct = []
    subjects = set()
    for flag in risk.sort_flags(open_flags):
        if flag["subject"] not in subjects:          # one item per subject
            subjects.add(flag["subject"])
            distinct.append(flag)
    urgent = [flag for flag in distinct if flag["severity"] in (risk.CRITICAL, risk.WARNING)]
    info = [flag for flag in distinct if flag["severity"] == risk.INFO]
    good = [positive_item(positive) for positive in positive_list]

    if urgent:
        items = [flag_item(flag) for flag in urgent + info] + good
        headline = None
    else:
        items = good + [flag_item(flag) for flag in info]
        headline = NO_URGENT_ISSUES
    return {"headline": headline, "items": items[:count]}


def flag_counts(open_flags):
    """How many open flags there are of each severity: {"critical": 1, "warning": 2, "info": 0}."""
    counts = {severity: 0 for severity in risk.SEVERITY_ORDER}
    for flag in open_flags:
        counts[flag["severity"]] += 1
    return counts


def status_text(counts):
    """One line for the header, e.g. "1 critical, 6 warnings, 2 info" or "No open flags"."""
    parts = []
    if counts[risk.CRITICAL]:
        parts.append(f"{counts[risk.CRITICAL]} critical")
    if counts[risk.WARNING]:
        parts.append(f"{counts[risk.WARNING]} warning" + ("" if counts[risk.WARNING] == 1 else "s"))
    if counts[risk.INFO]:
        parts.append(f"{counts[risk.INFO]} info")
    return ", ".join(parts) if parts else "No open flags"


# ---------------------------------------------------------------------------
# Home screen: health cards (windowed app, Step 14a)
#
# Each card is a dictionary with:
#   key       "cash", "profit", "budget", or "attention"
#   title     the owner's question, e.g. "Will I run out of cash?"
#   level     "critical", "warning", "info", "good", or "none" (not enough data)
#   headline  one plain sentence with the answer
#   detail    one or two sentences with the numbers behind it
#   action    the page to open next: "import", "cash", "performance",
#             "budget", or "attention"
# The levels follow the same rules as the risk checks, so the home screen
# and "What needs my attention?" never disagree.
# ---------------------------------------------------------------------------

def plural(count, word, many=None):
    """A count with a word: 1 month, 5 months, plural(2, "category", "categories")."""
    if count == 1:
        return f"{count:,} {word}"
    return f"{count:,} {many or word + 's'}"


def make_card(key, title, level, headline, detail, action):
    """One health card (fields described above)."""
    return {"key": key, "title": title, "level": level, "headline": headline,
            "detail": detail, "action": action}


def waiting_card(key, title):
    """A card for when there isn't a complete month of transactions yet."""
    return make_card(key, title, NONE, "Not enough data yet.",
                     "Import at least one complete month of bank transactions to see this.",
                     "import")


def more_serious(first, second):
    """The more serious of two levels ("ok" counts as good)."""
    first = GOOD if first == "ok" else first
    second = GOOD if second == "ok" else second
    return min(first, second, key=CARD_LEVELS.index)


def cash_card(profile, transactions, types, settings, month):
    """Will I run out of cash? Uses the cash forecast's runway and cushion."""
    title = "Will I run out of cash?"
    if month is None:
        cash = statements.current_cash(profile, transactions, types)
        return make_card("cash", title, NONE, f"{risk.money(cash)} in the bank.",
                         "Import at least one complete month of bank transactions to see how "
                         "long it will last.", "import")
    result = forecast.build_forecast(profile, transactions, types, settings)
    cash, runway = result["start_cash"], result["runway_months"]
    if cash <= 0:
        headline = f"Your cash is at {risk.money(cash)}."
    elif runway is None:
        headline = f"{risk.money(cash)} in the bank, and more is coming in than going out."
    else:
        headline = (f"{risk.money(cash)} in the bank: about {runway:.1f} months at your "
                    "current pace.")

    cushion = risk.money(result["cushion"])
    # In time order: the cushion first, then running out.
    if result["below_cushion_now"]:
        sentences = [f"It's already below your safety cushion of {cushion}."]
    elif result["cushion_breach"] is not None:
        sentences = [f"It falls below your safety cushion of {cushion} in "
                     f"{month_label(result['cushion_breach']['month'])}."]
    else:
        sentences = [f"It stays above your safety cushion of {cushion} for the next "
                     f"{plural(len(result['months']), 'month')}."]
    if result["zero_cash"] is not None:
        sentences.append(f"At this pace, it runs out in "
                         f"{month_label(result['zero_cash']['month'])}.")
    if result["limited_data"]:
        months = len(statements.complete_months(transactions))
        sentences.append(f"This is based on only {plural(months, 'complete month')}, so treat "
                         "it as a rough guide.")

    level = more_serious(forecast.runway_level(result, settings), forecast.cushion_level(result))
    return make_card("cash", title, level, headline, " ".join(sentences), "cash")


def profit_card(profile, transactions, types, month):
    """Am I making money? The latest complete month's net cash income and margins."""
    title = "Am I making money?"
    if month is None:
        return waiting_card("profit", title)
    label = month_label(month)
    pl = statements.monthly_pl(transactions, types, month)
    net = pl["net_cash_income"]
    if net >= 0:
        headline = f"You made {risk.money(net)} in {label} after costs and loan payments."
    else:
        headline = f"You lost {risk.money(-net)} in {label} after costs and loan payments."

    gross, net_margin = pl["gross_margin_pct"], pl["net_margin_pct"]
    gross_target = profile["target_gross_margin_pct"]
    net_target = profile["target_net_margin_pct"]
    if gross is None:
        detail = f"There was no revenue in {label}, so margins can't be worked out."
        meets_targets = False
    else:
        detail = (f"Gross margin {gross:.1f}% (your target: {gross_target:g}%). "
                  f"Net margin {net_margin:.1f}% (your target: {net_target:g}%).")
        meets_targets = gross >= gross_target and net_margin >= net_target
    if pl["uncategorized_in"] or pl["uncategorized_out"]:
        detail += " Uncategorized transactions aren't counted until you sort them."

    level = GOOD if net >= 0 and meets_targets else risk.WARNING
    return make_card("profit", title, level, headline, detail, "performance")


def budget_card(transactions, types, budget, settings, month):
    """Am I on budget? The latest complete month compared with the budget."""
    title = "Am I on budget?"
    if month is None:
        return waiting_card("budget", title)
    if not budget:
        return make_card("budget", title, NONE, "No budget yet.",
                         "CashPilot can suggest one from your recent months. It takes about a "
                         "minute.", "budget")
    label = month_label(month)
    rows = statements.budget_vs_actual(transactions, types, budget, month, settings)
    over = [row for row in rows if row["status"] == statements.OVER_BUDGET]
    under = [row for row in rows if row["status"] == statements.UNDER_TARGET]
    if not over and not under:
        return make_card("budget", title, GOOD, f"On budget in {label}.",
                         "Every category you budgeted for was on track.", "budget")

    parts = []
    if over:
        parts.append(plural(len(over), "category", "categories") + " over budget")
    if under:
        parts.append("revenue below budget")
    headline = f"{' and '.join(parts).capitalize()} in {label}."

    # The biggest differences first, in dollars.
    problems = sorted(over + under, key=lambda row: -abs(row["variance"]))
    sentences = [f"{row['category']}: {risk.money(abs(row['variance']))} "
                 f"{'over' if row['status'] == statements.OVER_BUDGET else 'under'} budget."
                 for row in problems[:ITEM_COUNT]]
    if len(problems) > ITEM_COUNT:
        sentences.append(f"And {len(problems) - ITEM_COUNT} more.")
    return make_card("budget", title, risk.WARNING, headline, " ".join(sentences), "budget")


def attention_card(open_flags, month):
    """What needs my attention? The open risk flags (after the owner's reviews)."""
    title = "What needs my attention?"
    if month is None:
        return waiting_card("attention", title)
    if not open_flags:
        return make_card("attention", title, GOOD, "Nothing needs your attention right now.",
                         "Every check passed, or you've already reviewed what it found.",
                         "attention")
    flags = risk.sort_flags(open_flags)
    counts = flag_counts(flags)
    if counts[risk.CRITICAL] or counts[risk.WARNING]:
        headline = f"{plural(len(flags), 'thing')} to look at: {status_text(counts)}."
    else:
        headline = f"Nothing urgent: {plural(len(flags), 'item')} to glance at when you have time."
    detail = f"Most important: {flags[0]['title']}."
    marked = [flag for flag in flags
              if (flag.get("review") or {}).get("decision") == "needs_action"]
    if marked:
        detail += f" You marked {len(marked)} as \"Needs action\"."
    return make_card("attention", title, flags[0]["severity"], headline, detail, "attention")


def health_cards(profile, transactions, types, budget, settings, open_flags):
    """
    The home screen's four cards, in this order: cash, profit, budget,
    attention. `open_flags` comes from risk.apply_reviews(), so flags the
    owner has already reviewed don't count.
    """
    month = statements.latest_complete_month(transactions)
    return [cash_card(profile, transactions, types, settings, month),
            profit_card(profile, transactions, types, month),
            budget_card(transactions, types, budget, settings, month),
            attention_card(open_flags, month)]


# ---------------------------------------------------------------------------
# Home screen: next steps (the monthly routine)
#
# Each step is {"text": one sentence, "action": the page to open}, in this
# order: import, sort uncategorized, look at flags, set a budget, share. Only
# the first NEXT_STEP_COUNT are returned, so the owner sees a short list.
# ---------------------------------------------------------------------------

def next_steps(profile, transactions, budget, open_flags, today=None, count=NEXT_STEP_COUNT):
    """What the owner could do next, most useful first (rules above)."""
    if not transactions:
        return [{"text": "Import your bank transactions: download a CSV file from your bank's "
                         "website, then choose Import.", "action": "import"}]
    today = today or date.today()
    steps = []
    has_month = statements.latest_complete_month(transactions) is not None
    last_date = max(transaction["date"] for transaction in transactions)
    if not has_month:
        steps.append({"text": "Import more transactions: CashPilot needs at least one complete "
                              "month to check your numbers.", "action": "import"})
    elif (not profile.get("is_sample")
          and date.fromisoformat(last_date) + timedelta(days=STALE_DATA_DAYS) < today):
        steps.append({"text": f"Your transactions end on {last_date}. Import your latest bank "
                              "file to bring your numbers up to date.", "action": "import"})

    uncategorized = len([transaction for transaction in transactions
                         if transaction["category"] == categorizer.UNCATEGORIZED])
    if uncategorized:
        they = "it counts" if uncategorized == 1 else "they count"
        steps.append({"text": f"Sort {plural(uncategorized, 'uncategorized transaction')} so "
                              f"{they} in your numbers.", "action": "transactions"})

    urgent = [flag for flag in open_flags if flag["severity"] in (risk.CRITICAL, risk.WARNING)]
    if urgent:
        need = "needs" if len(urgent) == 1 else "need"
        steps.append({"text": f"Look at the {plural(len(urgent), 'thing')} that {need} your "
                              "attention.", "action": "attention"})

    if has_month and not budget:
        steps.append({"text": "Set a monthly budget: CashPilot can suggest one from your recent "
                              "months.", "action": "budget"})
    if has_month:
        steps.append({"text": "Make a report to share with your bank, investors, or advisors.",
                      "action": "share"})
    return steps[:count]


# ---------------------------------------------------------------------------
# The Monthly check-in (windowed app, Step 20a)
#
# The monthly routine (spec section 2.3) as seven steps. Each is
# {"key", "title", "status", "detail", "action"}, where status is:
#   done      finished for this month (worked out from the data)
#   to_do     something to do now
#   look      nothing to tick off: read the answer (e.g. how the month went)
#   optional  only if needed (sharing a report)
#   waiting   needs a complete month of transactions first
# Statuses come only from the data, never from which pages were opened.
# ---------------------------------------------------------------------------

CHECK_IN_STATUSES = ["done", "to_do", "look", "optional", "waiting"]


def check_in(profile, transactions, types, budget, settings, open_flags, audit_rows, today=None):
    """The Monthly check-in's steps, in the routine's order (rules above)."""
    today = today or date.today()
    steps = []

    def step(key, title, status, detail, action):
        steps.append({"key": key, "title": title, "status": status, "detail": detail,
                      "action": action})

    # 1. Import.
    import_title = "Bring in your latest bank transactions"
    if not transactions:
        step("import", import_title, "to_do",
             "No transactions yet. Download a CSV file from your bank's website.", "import")
    else:
        last_date = max(transaction["date"] for transaction in transactions)
        if profile.get("is_sample"):
            step("import", import_title, "done",
                 f"Sample data: it ends on {last_date} and can't be updated.", "import")
        elif date.fromisoformat(last_date) + timedelta(days=STALE_DATA_DAYS) < today:
            step("import", import_title, "to_do",
                 f"Your transactions end on {last_date}. Import your latest bank file.", "import")
        else:
            step("import", import_title, "done", f"Your transactions run to {last_date}.",
                 "import")

    month = statements.latest_complete_month(transactions)
    if month is None:
        for key, title, action in (
                ("sort", "Sort any uncategorized transactions", "transactions"),
                ("performance", "See how the month went", "performance"),
                ("budget", "Compare with your budget", "budget"),
                ("cash", "Check how long your cash will last", "cash"),
                ("attention", "Deal with what needs your attention", "attention"),
                ("share", "Share a report, if someone needs one", "share")):
            step(key, title, "waiting", "After you import at least one complete month.", action)
        return steps

    cards = {card["key"]: card
             for card in health_cards(profile, transactions, types, budget, settings, open_flags)}

    # 2. Sort.
    waiting = len([t for t in transactions if t["category"] == categorizer.UNCATEGORIZED])
    if waiting:
        step("sort", "Sort any uncategorized transactions", "to_do",
             f"{plural(waiting, 'transaction')} to sort, so "
             f"{'it counts' if waiting == 1 else 'they count'} in your numbers.", "transactions")
    else:
        step("sort", "Sort any uncategorized transactions", "done",
             "Every transaction has a category.", "transactions")

    # 3-5. Read the answers.
    step("performance", f"See how {month_label(month)} went", "look",
         cards["profit"]["headline"], "performance")
    if budget:
        step("budget", "Compare with your budget", "look", cards["budget"]["headline"], "budget")
    else:
        step("budget", "Compare with your budget", "to_do",
             "No budget yet. CashPilot can suggest one from your recent months.", "budget")
    step("cash", "Check how long your cash will last", "look", cards["cash"]["headline"],
         "cash")

    # 6. Attention.
    urgent = [flag for flag in open_flags if flag["severity"] in (risk.CRITICAL, risk.WARNING)]
    if urgent:
        need = "needs" if len(urgent) == 1 else "need"
        step("attention", "Deal with what needs your attention", "to_do",
             f"{plural(len(urgent), 'thing')} {need} a look, starting with: "
             f"{risk.sort_flags(urgent)[0]['title']}.", "attention")
    else:
        step("attention", "Deal with what needs your attention", "done",
             "Nothing urgent is open.", "attention")

    # 7. Share (only if someone needs a report).
    this_month = today.isoformat()[:7]
    made = any(row["action"] == "report_generated" and row["timestamp"][:7] == this_month
               for row in audit_rows)
    if made:
        step("share", "Share a report, if someone needs one", "done",
             "You made a report this month.", "share")
    else:
        step("share", "Share a report, if someone needs one", "optional",
             "Make one when your bank, investors, or advisors need it.", "share")
    return steps


def check_in_progress(steps):
    """(steps done, steps to tick off): only "done" and "to do" steps count."""
    done = len([step for step in steps if step["status"] == "done"])
    to_do = len([step for step in steps if step["status"] == "to_do"])
    return done, done + to_do
