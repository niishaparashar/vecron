import unittest

from recommender.content_based import location_matches


class ProfileLocationTests(unittest.TestCase):
    def test_country_matches_provider_location_components(self):
        for location in ("United Kingdom", "UK", "London, United Kingdom", "France / UK"):
            self.assertTrue(location_matches("United Kingdom", location))
        self.assertTrue(location_matches("United States", "USA, Canada, USA timezones"))
        self.assertTrue(location_matches("Türkiye", "Turkey"))
        self.assertTrue(location_matches("India", "Bengaluru, India"))

    def test_no_substring_or_missing_location_matches(self):
        self.assertFalse(location_matches("India", "Indiana, USA"))
        self.assertFalse(location_matches("United Kingdom", "France"))
        self.assertFalse(location_matches("India", None))

    def test_legacy_locations_and_unrestricted_preference(self):
        self.assertTrue(location_matches("uk", "United Kingdom"))
        self.assertTrue(location_matches("Bangalore", "Bangalore"))
        self.assertTrue(location_matches("Anywhere", None))
        self.assertTrue(location_matches("Remote", "Remote"))
