"""Phone codes, nested places, and start/end dates."""

import unittest

from services.geo_phone import format_period, nest_location, parse_period, place_keys, with_extension


class GeoPhoneTests(unittest.TestCase):
    def test_phone_keeps_the_code_in_the_number(self):
        self.assertEqual(with_extension("9876543210", "India"), "+91 9876543210")
        self.assertEqual(with_extension("9876543210", None), "9876543210")
        self.assertEqual(with_extension("301-525-9205", None), "301-525-9205")
        self.assertEqual(with_extension("+1 (415) 555-1212", None), "+1 4155551212")
        self.assertEqual(with_extension("4155551212", "United States"), "+1 4155551212")
        self.assertEqual(with_extension("", "India"), "")

    def test_location_nests_country_state_and_city(self):
        self.assertEqual(
            nest_location("Hyderabad, India"),
            {"country": "India", "state": "Telangana", "city": "Hyderabad"},
        )
        self.assertEqual(
            nest_location("San Francisco, CA"),
            {"country": "United States", "state": "California", "city": "San Francisco"},
        )
        self.assertEqual(
            nest_location(""),
            {"country": None, "state": None, "city": None},
        )

    def test_dates_are_start_and_end(self):
        self.assertEqual(
            parse_period("Jan 2020 - Present"),
            {"start_date": "2020-01", "end_date": "Present"},
        )
        self.assertEqual(
            parse_period({"start_date": "2016", "end_date": "2020"}),
            {"start_date": "2016", "end_date": "2020"},
        )
        self.assertEqual(format_period({"start_date": "2016", "end_date": "2020"}), "2016 - 2020")

    def test_place_keys_are_stable_codes(self):
        india = place_keys(nest_location("Hyderabad, India"))
        self.assertEqual(india, {
            "country_code": "IN",
            "state_code": "IN-TG",
            "city_code": "IN-TG-HYD",
        })
        united_states = place_keys(nest_location("San Francisco, CA"))
        self.assertEqual(united_states, {
            "country_code": "US",
            "state_code": "US-CA",
            "city_code": "US-CA-SFO",
        })


if __name__ == "__main__":
    unittest.main()
