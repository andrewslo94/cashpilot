"""
Tests for cashpilot/profile.py: templates, validation, creating and loading
businesses, sample businesses, settings, and later edits.

Every test works inside a temporary businesses folder that is deleted
afterwards, so the real businesses/ folder is never touched.

Run all tests with:   python -m unittest discover tests
"""

import json
import tempfile
import unittest
from pathlib import Path

from cashpilot import profile as prof
from cashpilot import storage


def valid_loan(**changes):
    """A valid loan, with any field replaced by `changes`."""
    loan = {"name": "Equipment loan", "balance": 20000.0, "annual_rate_pct": 6.0,
            "monthly_payment": 600.0, "remaining_months": 36, "is_variable": False}
    loan.update(changes)
    return loan


class ProfileTestCase(unittest.TestCase):
    """Gives each test a fresh temporary businesses folder in self.businesses_dir."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.businesses_dir = Path(temp.name) / "businesses"

    def make_profile(self, **changes):
        """A valid new profile for 'Test Cafe', with any field replaced by `changes`."""
        profile = prof.new_profile("Test Cafe", "coffee_shop", 25000.0, "2026-11-30")
        profile.update(changes)
        return profile


class TestTemplates(ProfileTestCase):

    def test_four_templates_with_general_last(self):
        templates = prof.list_templates()
        self.assertEqual(len(templates), 4)
        self.assertEqual(templates[-1]["template_id"], "general_small_business")

    def test_unknown_template(self):
        with self.assertRaises(prof.ProfileError):
            prof.load_template("space_mining")


class TestNewProfile(ProfileTestCase):

    def test_defaults_come_from_the_template(self):
        profile = self.make_profile()
        self.assertEqual(profile["slug"], "test_cafe")
        self.assertEqual(profile["target_gross_margin_pct"], 65)    # coffee_shop default
        self.assertEqual(profile["target_net_margin_pct"], 8)
        self.assertFalse(profile["is_sample"])
        self.assertEqual(profile["loans"], [])

    def test_targets_can_be_chosen(self):
        profile = prof.new_profile("Test Cafe", "coffee_shop", 0, "2026-11-30",
                                   target_gross_margin_pct=70, target_net_margin_pct=12)
        self.assertEqual(profile["target_gross_margin_pct"], 70)
        self.assertEqual(profile["opening_cash"], 0)

    def test_every_problem_is_reported_at_once(self):
        with self.assertRaises(prof.ProfileError) as context:
            prof.new_profile("   ", "coffee_shop", -5, "2026-13-45",
                             target_gross_margin_pct=150,
                             settings={"min_cash_cushion_months": -1})
        problems = context.exception.problems
        self.assertIn("Business name can't be blank.", problems)
        self.assertIn("Opening cash must be a number, $0 or more.", problems)
        self.assertIn("Opening cash date must be a real date written YYYY-MM-DD.", problems)
        self.assertIn("Target gross margin must be a percentage from 0 to 100.", problems)
        self.assertTrue(any("Minimum cash cushion" in p for p in problems))

    def test_name_needs_a_letter_or_number(self):
        with self.assertRaises(prof.ProfileError):
            prof.new_profile("!!!", "coffee_shop", 100, "2026-11-30")


class TestValidation(ProfileTestCase):

    def test_valid_loan_has_no_problems(self):
        self.assertEqual(prof.find_loan_problems(valid_loan()), [])

    def test_loan_problems(self):
        self.assertTrue(prof.find_loan_problems(valid_loan(remaining_months=0)))
        self.assertTrue(prof.find_loan_problems(valid_loan(remaining_months=12.5)))
        self.assertTrue(prof.find_loan_problems(valid_loan(annual_rate_pct=101)))
        self.assertTrue(prof.find_loan_problems(valid_loan(balance=-100)))
        self.assertTrue(prof.find_loan_problems(valid_loan(name="")))
        self.assertTrue(prof.find_loan_problems(valid_loan(is_variable="yes")))
        # $20,000 at 6% has $100/month interest, so a $90 payment never pays it off.
        self.assertTrue(prof.find_loan_problems(valid_loan(monthly_payment=90)))

    def test_new_loan_builds_or_rejects(self):
        loan = prof.new_loan(" Van loan ", 15000, 7.0, 400, 48, is_variable=True)
        self.assertEqual(loan["name"], "Van loan")
        with self.assertRaises(prof.ProfileError):
            prof.new_loan("Van loan", 15000, 7.0, 400, 0)

    def test_real_config_passes_the_setting_rules(self):
        config = storage.load_config()
        self.assertEqual(prof.find_setting_problems(config), [])
        self.assertEqual(set(config), set(prof.SETTING_RULES))

    def test_setting_problems(self):
        self.assertTrue(prof.find_setting_problems({"forecast_lookback_months": 2.5}))
        self.assertTrue(prof.find_setting_problems({"budget_overrun_pct": 150}))
        self.assertTrue(prof.find_setting_problems({"min_dscr": "high"}))
        self.assertTrue(prof.find_setting_problems({"not_a_setting": 1}))
        self.assertEqual(prof.find_setting_problems({"min_dscr": 1.5}), [])

    def test_bool_is_not_a_number(self):
        self.assertFalse(prof.is_number(True))
        self.assertTrue(prof.is_number(0))


class TestEffectiveSettings(ProfileTestCase):

    def test_overrides_replace_defaults(self):
        config = storage.load_config()
        profile = self.make_profile(settings={"min_cash_cushion_months": 4})
        settings = prof.effective_settings(profile, config)
        self.assertEqual(settings["min_cash_cushion_months"], 4)       # override
        self.assertEqual(settings["forecast_lookback_months"], 3)     # default

    def test_warning_level_must_not_be_below_critical(self):
        config = storage.load_config()
        profile = self.make_profile(settings={"runway_warning_months": 2})   # critical is 3
        with self.assertRaises(prof.ProfileError):
            prof.effective_settings(profile, config)

    def test_missing_config_setting_is_reported(self):
        config = storage.load_config()
        del config["min_dscr"]
        with self.assertRaises(prof.ProfileError):
            prof.effective_settings(self.make_profile(), config)


class TestCreateAndLoad(ProfileTestCase):

    def test_create_saves_profile_folder_and_audit_entry(self):
        folder = prof.create_business(self.make_profile(), self.businesses_dir)
        self.assertEqual(folder, self.businesses_dir / "test_cafe")
        self.assertTrue((folder / "reports").is_dir())
        self.assertEqual(prof.load_profile(folder)["business_name"], "Test Cafe")
        log = storage.read_audit_log(folder)
        self.assertEqual(log[0]["action"], "business_created")

    def test_same_name_cannot_be_created_twice(self):
        prof.create_business(self.make_profile(), self.businesses_dir)
        with self.assertRaises(prof.ProfileError):
            prof.create_business(self.make_profile(business_name="TEST cafe!"),
                                 self.businesses_dir)

    def test_load_reports_a_hand_damaged_profile(self):
        folder = prof.create_business(self.make_profile(), self.businesses_dir)
        data = json.loads((folder / "profile.json").read_text(encoding="utf-8"))
        data["target_net_margin_pct"] = 500
        (folder / "profile.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(prof.ProfileError):
            prof.load_profile(folder)

    def test_load_missing_profile(self):
        with self.assertRaises(prof.ProfileError):
            prof.load_profile(self.businesses_dir / "nobody")

    def test_name_problem(self):
        self.assertIsNone(prof.name_problem("Test Cafe", self.businesses_dir))
        self.assertIsNotNone(prof.name_problem("  ", self.businesses_dir))
        self.assertIsNotNone(prof.name_problem("!!!", self.businesses_dir))
        prof.create_business(self.make_profile(), self.businesses_dir)
        self.assertIsNotNone(prof.name_problem("test cafe", self.businesses_dir))
        # A business may keep its own name when renaming.
        self.assertIsNone(prof.name_problem("Test Cafe", self.businesses_dir, own_slug="test_cafe"))


class TestSampleBusinesses(ProfileTestCase):

    def test_three_samples_listed_in_menu_order(self):
        names = [s["business_name"] for s in prof.list_sample_businesses()]
        self.assertEqual(names, ["Riverbend Coffee Co.", "Nimbus Labs", "Brightpath Agency"])

    def test_every_sample_loads_and_is_valid(self):
        for slug in prof.SAMPLE_SLUGS:
            with self.subTest(sample=slug):
                folder = prof.load_sample_business(slug, self.businesses_dir)
                profile = prof.load_profile(folder)
                self.assertTrue(profile["is_sample"])
                self.assertTrue((folder / "budget.json").exists())
                self.assertEqual(storage.read_audit_log(folder)[0]["action"], "business_created")
                prof.effective_settings(profile, storage.load_config())   # no error

    def test_loading_twice_needs_reset_and_reset_restores_original(self):
        folder = prof.load_sample_business("nimbus_labs", self.businesses_dir)
        self.assertTrue(prof.sample_is_loaded("nimbus_labs", self.businesses_dir))
        with self.assertRaises(prof.ProfileError):
            prof.load_sample_business("nimbus_labs", self.businesses_dir)

        changed = prof.update_profile(folder, prof.load_profile(folder),
                                      {"target_net_margin_pct": 5})
        self.assertEqual(changed["target_net_margin_pct"], 5)

        prof.load_sample_business("nimbus_labs", self.businesses_dir, reset=True)
        self.assertEqual(prof.load_profile(folder)["target_net_margin_pct"], 0)
        self.assertEqual(len(storage.read_audit_log(folder)), 1)    # fresh log

    def test_reset_never_replaces_a_real_business(self):
        real = prof.new_profile("Nimbus Labs", "saas_startup", 1000, "2026-11-30")
        prof.create_business(real, self.businesses_dir)     # same slug as the sample
        with self.assertRaises(prof.ProfileError):
            prof.load_sample_business("nimbus_labs", self.businesses_dir, reset=True)
        self.assertFalse(prof.load_profile(self.businesses_dir / "nimbus_labs")["is_sample"])


class TestUpdates(ProfileTestCase):

    def setUp(self):
        super().setUp()
        self.folder = prof.create_business(self.make_profile(), self.businesses_dir)
        self.profile = prof.load_profile(self.folder)

    def test_change_is_saved_and_logged(self):
        updated = prof.update_profile(self.folder, self.profile,
                                      {"target_gross_margin_pct": 60,
                                       "large_payment_threshold": 2500})
        self.assertEqual(prof.load_profile(self.folder), updated)
        self.assertEqual(updated["settings"]["large_payment_threshold"], 2500)
        last = storage.read_audit_log(self.folder)[-1]
        self.assertEqual(last["action"], "settings_changed")
        self.assertIn("Target gross margin (%): 65 -> 60", last["details"])

    def test_invalid_change_saves_nothing(self):
        with self.assertRaises(prof.ProfileError):
            prof.update_profile(self.folder, self.profile, {"target_gross_margin_pct": 101})
        self.assertEqual(prof.load_profile(self.folder), self.profile)
        self.assertEqual(len(storage.read_audit_log(self.folder)), 1)

    def test_settings_that_conflict_with_config_save_nothing(self):
        config = storage.load_config()
        with self.assertRaises(prof.ProfileError):
            # Warning at 2 months would be below the default critical level of 3.
            prof.update_profile(self.folder, self.profile, {"runway_warning_months": 2},
                                config=config)
        self.assertEqual(prof.load_profile(self.folder), self.profile)
        updated = prof.update_profile(self.folder, self.profile, {"runway_warning_months": 9},
                                      config=config)
        self.assertEqual(updated["settings"]["runway_warning_months"], 9)

    def test_none_restores_the_default_setting(self):
        updated = prof.update_profile(self.folder, self.profile, {"min_dscr": 1.5})
        updated = prof.update_profile(self.folder, updated, {"min_dscr": None})
        self.assertNotIn("min_dscr", updated["settings"])

    def test_no_real_change_writes_no_log_entry(self):
        prof.update_profile(self.folder, self.profile, {"target_gross_margin_pct": 65})
        self.assertEqual(len(storage.read_audit_log(self.folder)), 1)

    def test_rename_keeps_the_folder(self):
        updated = prof.update_profile(self.folder, self.profile,
                                      {"business_name": "  Test Cafe & Bakery "})
        self.assertEqual(updated["business_name"], "Test Cafe & Bakery")
        self.assertEqual(updated["slug"], "test_cafe")

    def test_unknown_field_is_rejected(self):
        with self.assertRaises(prof.ProfileError):
            prof.update_profile(self.folder, self.profile, {"slug": "hacked"})

    def test_add_and_remove_loan(self):
        updated = prof.add_loan(self.folder, self.profile, valid_loan())
        self.assertEqual(len(prof.load_profile(self.folder)["loans"]), 1)
        updated = prof.remove_loan(self.folder, updated, 0)
        self.assertEqual(prof.load_profile(self.folder)["loans"], [])
        with self.assertRaises(prof.ProfileError):
            prof.remove_loan(self.folder, updated, 0)
        actions = [row["action"] for row in storage.read_audit_log(self.folder)]
        self.assertEqual(actions, ["business_created", "settings_changed", "settings_changed"])


if __name__ == "__main__":
    unittest.main()
