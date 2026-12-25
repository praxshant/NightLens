"""Regression checks for the dataset-specific cleaning and accounting rules."""
import json
import unittest

import pandas as pd

from src.config import PROCESSED_DIR, REPORTS_DIR


class TestNightLensMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.audit = json.loads((PROCESSED_DIR / "data_audit.json").read_text(encoding="utf-8"))
        cls.deliveries = pd.read_csv(PROCESSED_DIR / "orders_enriched.csv")
        cls.refunds = pd.read_csv(PROCESSED_DIR / "refunds_enriched.csv")
        cls.calendar = pd.read_csv(PROCESSED_DIR / "store_night_calendar.csv")
        cls.assignments = pd.read_csv(PROCESSED_DIR / "customer_experiment.csv")
        cls.experiment = json.loads((REPORTS_DIR / "experiment_results.json").read_text(encoding="utf-8"))
        cls.weekly_effects = pd.read_csv(REPORTS_DIR / "experiment_weekly_effects.csv")
        cls.city_balance = pd.read_csv(REPORTS_DIR / "experiment_assignment_city_balance.csv")

    def test_known_cleaning_counts(self) -> None:
        self.assertEqual(self.audit["raw_order_rows"], 340249)
        self.assertEqual(self.audit["duplicate_event_rows_removed"], 3702)
        self.assertEqual(self.audit["utc_stamped_raw_rows"], 102224)
        self.assertEqual(self.audit["city_alias_rows_standardized"], 56377)
        self.assertEqual(self.audit["cancelled_event_rows_excluded_from_delivery_metrics"], 8661)
        self.assertEqual(self.audit["clean_delivered_orders"], 316981)

    def test_one_delivered_event_per_order(self) -> None:
        self.assertFalse(self.deliveries["order_id"].duplicated().any())
        self.assertFalse(self.deliveries["is_test"].astype(str).str.casefold().eq("true").any())

    def test_refunds_reconcile_to_parents_once(self) -> None:
        self.assertEqual(self.audit["unmatched_refund_events"], 0)
        self.assertTrue(self.refunds["refund_amount"].ge(0).all())
        self.assertTrue(self.refunds["order_id"].notna().all())

    def test_store_night_cost_coverage_is_complete(self) -> None:
        self.assertEqual(len(self.calendar), 16 * 56)
        self.assertTrue(self.calendar["fixed_night_store_cost"].eq(2300).all())

    def test_experiment_assignment_is_unique(self) -> None:
        self.assertFalse(self.assignments["customer_id"].duplicated().any())
        self.assertEqual(len(self.assignments), 42000)

    def test_all_assigned_experiment_evidence_is_reproducible(self) -> None:
        all_assigned = self.experiment["all_assigned_population"]
        self.assertEqual(all_assigned["n"], 42000)
        self.assertAlmostEqual(all_assigned["primary_adjusted_itt_hc2"]["estimate"], -7.4506748, places=5)
        self.assertAlmostEqual(all_assigned["secondary"]["night_conversion"]["estimate"], 0.0035310, places=5)
        self.assertAlmostEqual(all_assigned["secondary"]["night_aov_ratio_delta"]["estimate"], 0.9932187, places=5)

    def test_assignment_ratio_diagnostics_cover_full_and_eligible_populations(self) -> None:
        diagnostics = self.experiment["randomization_diagnostics"]
        self.assertEqual((diagnostics["all_assigned"]["treated"], diagnostics["all_assigned"]["control"]), (21098, 20902))
        self.assertAlmostEqual(diagnostics["all_assigned"]["srm_p_value"], 0.3413494, places=6)
        self.assertEqual((diagnostics["eligible"]["treated"], diagnostics["eligible"]["control"]), (13190, 12854))
        self.assertAlmostEqual(diagnostics["eligible"]["srm_p_value"], 0.0379080, places=6)
        eligible_cities = self.city_balance.loc[self.city_balance["population"].eq("eligible")]
        self.assertEqual(len(eligible_cities), 4)
        self.assertTrue(eligible_cities["srm_p_value"].gt(0.05).all())
        self.assertAlmostEqual(diagnostics["eligible"]["city_assignment_chi_square_p_value"], 0.6335639, places=6)

    def test_adjusted_margin_and_novelty_inference_use_corrected_models(self) -> None:
        primary = self.experiment["primary_adjusted_itt_hc2"]
        self.assertIn("city fixed effects", primary["adjustment"])
        self.assertLess(primary["ci_upper"], 0)
        novelty = self.experiment["novelty"]
        self.assertEqual(novelty["covariance"], "customer-clustered")
        self.assertEqual(novelty["customer_clusters"], 26044)
        self.assertLess(novelty["joint_treatment_by_week_p_value"], 0.001)

    def test_weekly_novelty_export_covers_full_eight_week_window(self) -> None:
        self.assertEqual(len(self.weekly_effects), 8)
        self.assertEqual(self.weekly_effects["week_number"].tolist(), list(range(1, 9)))
        self.assertTrue((self.weekly_effects["ci_lower"] <= self.weekly_effects["estimate"]).all())
        self.assertTrue((self.weekly_effects["estimate"] <= self.weekly_effects["ci_upper"]).all())


if __name__ == "__main__":
    unittest.main()
