import unittest

from services.role_ids import is_valid_role_id, jd_code, normalize_role_id


class RoleIdTests(unittest.TestCase):
    def test_jd_code_format(self):
        self.assertEqual(jd_code("HS-001", 1), "HS-001-01")
        self.assertEqual(jd_code("HS-012", 3), "HS-012-03")

    def test_normalize_role_id(self):
        self.assertEqual(normalize_role_id("hs-5"), "HS-005")
        self.assertTrue(is_valid_role_id("HS-005"))
        self.assertFalse(is_valid_role_id("HS-5"))


if __name__ == "__main__":
    unittest.main()