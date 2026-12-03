"""
Make the committed sample reports in sample_reports/, one per sample business,
so anyone (like the professor) can open a finished report without running
CashPilot (spec Feature 8, Definition of Done).

Run it from the project folder:   python scripts/generate_sample_reports.py

It loads the three sample businesses into a temporary folder, so your own
businesses/ folder is never touched. Before writing the reports it saves a few
Decision lab comparisons and what-if scenarios (the ones in TESTING.md), so
those sections of the reports have something to show:
  - Riverbend Coffee: a second espresso machine vs a weekend barista vs paying
    down the espresso loan; and the scenario "Revenue -20%".
  - Nimbus Labs: a $250,000 bank loan (9%, 60 months) vs selling equity at a
    $2,000,000 pre-money valuation.
  - Brightpath Agency: the scenario "Largest customer leaves".
Then it writes:
  sample_reports/riverbend_coffee_owner.html
  sample_reports/nimbus_labs_investor.html
  sample_reports/brightpath_agency_lender.html

The report date is fixed (REPORT_DATE), so the reports always describe the
same day, the day after the sample data ends.
"""

import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))     # lets this script "import cashpilot"

from cashpilot import categorizer, decisions, reports, scenarios, storage  # noqa: E402
from cashpilot import profile as profiles                                  # noqa: E402

REPORT_DATE = date(2026, 12, 1)
OUTPUT_DIR = PROJECT_ROOT / "sample_reports"
SAMPLE_REPORTS = {"riverbend_coffee": "owner", "nimbus_labs": "investor",
                  "brightpath_agency": "lender"}


def open_sample(slug, businesses_dir):
    """Load a sample business into businesses_dir. Returns what the examples need."""
    folder = profiles.load_sample_business(slug, businesses_dir)
    profile = profiles.load_profile(folder)
    types = categorizer.category_types(profiles.load_template(profile["template_id"]))
    settings = profiles.effective_settings(profile, storage.load_config())
    return {"folder": folder, "profile": profile, "types": types, "settings": settings,
            "transactions": storage.load_transactions(folder)}


def save_scenario(sample, key):
    """Run one preset what-if scenario and save it, as an owner would."""
    base = scenarios.baseline(sample["profile"], sample["transactions"], sample["types"],
                              sample["settings"])
    result = scenarios.run_scenario(base, scenarios.preset(key, base))
    record = scenarios.scenario_record(result,
                                       scenarios.scenario_assumptions(base, sample["settings"]))
    scenarios.save_scenario(sample["folder"], record, REPORT_DATE)


def starting_point(sample):
    return decisions.starting_point(sample["profile"], sample["transactions"], sample["types"],
                                    sample["settings"])


def riverbend_examples(sample):
    """Three uses of money, and a revenue drop."""
    settings = sample["settings"]
    options = [
        decisions.investment_option("Second espresso machine", 12000, 1500, 300, 36, 1000),
        decisions.hire_option("Weekend barista", 3200, settings["payroll_burden_pct"], 4500,
                              2, 24, 500),
        decisions.paydown_option("Pay down espresso loan", sample["profile"]["loans"][0], 10000),
    ]
    start = starting_point(sample)
    results = decisions.compare_options(options, start, settings)
    record = decisions.capital_record(results,
                                      decisions.capital_assumptions(start, settings, options))
    decisions.save_decision(sample["folder"], record, REPORT_DATE)
    save_scenario(sample, "revenue_20")


def nimbus_examples(sample):
    """TESTING.md scenario 2: a $250,000 loan vs equity at a $2M pre-money valuation."""
    start = starting_point(sample)
    results = decisions.compare_funding(250000, start, sample["settings"],
                                        {"annual_rate_pct": 9, "months": 60}, None, 2000000)
    record = decisions.funding_record(250000, results,
                                      decisions.funding_assumptions(start, sample["settings"]))
    decisions.save_decision(sample["folder"], record, REPORT_DATE)


def brightpath_examples(sample):
    """TESTING.md scenario 2: the largest customer (Lumen) leaves."""
    save_scenario(sample, "top_customer")


EXAMPLES = {"riverbend_coffee": riverbend_examples, "nimbus_labs": nimbus_examples,
            "brightpath_agency": brightpath_examples}


def generate_sample_reports(output_dir=OUTPUT_DIR):
    """Write the three sample reports into output_dir and return their paths."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    # A temporary folder is deleted automatically when the "with" block ends.
    with tempfile.TemporaryDirectory() as temp:
        for slug, audience in SAMPLE_REPORTS.items():
            sample = open_sample(slug, Path(temp))
            EXAMPLES[slug](sample)
            page = reports.build_report(sample["folder"], audience, REPORT_DATE)
            path = output_dir / f"{slug}_{audience}.html"
            with open(path, "w", encoding="utf-8", newline="\n") as file:
                file.write(page)
            paths.append(path)
    return paths


def main():
    print("Making the sample reports (SIMULATED SAMPLE DATA)...")
    for path in generate_sample_reports():
        print(f"  wrote {path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
