"""Years and domain gates, without a database."""

import unittest
from datetime import date

from services.candidate_filters import (
    canonical_domain,
    domains_match,
    experience_bounds,
    experience_rejection,
    format_experience_duration,
    infer_domain,
    minimum_years,
    months_from_experience,
    years_from_experience,
    years_rejection,
)


class FilterTests(unittest.TestCase):
    def test_domain_groups_sales_with_marketing(self):
        self.assertEqual(canonical_domain("technical"), "Technical")
        self.assertTrue(domains_match("Sales", "Marketing"))
        self.assertTrue(domains_match("Marketing", "Sales"))
        self.assertFalse(domains_match("Technical", "Sales"))
        self.assertFalse(domains_match("Technical", "Marketing"))
        self.assertTrue(domains_match("Technical", None))
        self.assertTrue(domains_match(None, "Sales"))
        self.assertEqual(infer_domain("Founding engineer. Python and API services."), "Technical")
        self.assertEqual(infer_domain("Brand campaigns and social content."), "Marketing")
        self.assertIsNone(infer_domain(""))

    def test_years_use_the_stated_range(self):
        self.assertEqual(experience_bounds("2-6 years"), (2, 6))
        self.assertEqual(experience_bounds("3+ years"), (3, None))
        self.assertEqual(experience_bounds("5 years"), (5, 5))
        self.assertEqual(experience_bounds("0+"), (0, None))
        self.assertEqual(experience_bounds(""), (None, None))
        self.assertEqual(minimum_years("2-6 years"), 2)
        self.assertIsNone(years_rejection(4, 2, 6))
        self.assertIn("under", years_rejection(1, 2, 6))
        self.assertIn("above", years_rejection(7, 2, 6))
        self.assertIsNone(years_rejection(9, 3, None))
        self.assertIsNone(years_rejection(None, 2, 6))

    def test_experience_periods_sum_to_years(self):
        experience = [
            {"period": "2021 - Present"},
            {"period": "2018 - 2020"},
        ]
        self.assertEqual(
            years_from_experience(experience, today=date(2026, 11, 25)),
            7,
        )

    def test_nested_dates_sum_the_same_way(self):
        experience = [
            {"period": {"start_date": "2021", "end_date": "Present"}},
            {"period": {"start_date": "2018", "end_date": "2020"}},
        ]
        self.assertEqual(
            years_from_experience(experience, today=date(2026, 11, 25)),
            7,
        )
        self.assertIsNone(years_from_experience([{"role": "Engineer", "period": ""}]))
        self.assertIsNone(years_from_experience([]))

    def test_month_precision_from_dates(self):
        experience = [{"period": {"start_date": "2021-06", "end_date": "2023-01"}}]
        self.assertEqual(months_from_experience(experience), 19)

    def test_experience_rejection_uses_month_labels(self):
        self.assertIsNone(experience_rejection(30, 24, 72))
        self.assertIn("under", experience_rejection(23, 24, None) or "")


if __name__ == "__main__":
    unittest.main()
