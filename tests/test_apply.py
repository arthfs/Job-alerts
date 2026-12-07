import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from apply import fill_application_fields, load_profile, profile_field_for_label, supported_platform


class ApplicationPreparationTests(unittest.TestCase):
    def test_detects_workday_and_greenhouse_urls(self):
        self.assertEqual(supported_platform("https://acme.wd5.myworkdayjobs.com/Jobs"), "Workday")
        self.assertEqual(supported_platform("https://boards.greenhouse.io/acme/jobs/123"), "Greenhouse")

    def test_rejects_unsupported_or_unsafe_urls(self):
        for url in (
            "https://example.com/job",
            "javascript:alert(1)",
            "https://user:password@boards.greenhouse.io/acme/jobs/123",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                supported_platform(url)

    def test_maps_only_known_contact_fields(self):
        profile = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.com",
            "phone": "555-0100",
        }
        self.assertEqual(profile_field_for_label("Full Name", profile), ("full_name", "Ada Lovelace"))
        self.assertEqual(profile_field_for_label("Email Address", profile), ("email", "ada@example.com"))
        self.assertIsNone(profile_field_for_label("Are you legally authorized to work?", profile))
        self.assertIsNone(profile_field_for_label("Address line 2", {"street_address": "1 Main St"}))

    def test_loads_local_profile_and_rejects_unknown_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            path.write_text(json.dumps({"email": " ada@example.com "}), encoding="utf-8")
            self.assertEqual(load_profile(path), {"email": "ada@example.com"})
            path.write_text(json.dumps({"password": "do-not-store"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                load_profile(path)

    def test_fills_blank_known_field_and_preserves_existing_value(self):
        blank = MagicMock()
        blank.tag_name = "input"
        blank.is_displayed.return_value = True
        blank.is_enabled.return_value = True
        blank.get_attribute.side_effect = lambda name: {
            "type": "email",
            "readonly": None,
            "value": "",
        }.get(name)
        existing = MagicMock()
        existing.tag_name = "input"
        existing.is_displayed.return_value = True
        existing.is_enabled.return_value = True
        existing.get_attribute.side_effect = lambda name: {
            "type": "email",
            "readonly": None,
            "value": "already@example.com",
        }.get(name)
        driver = MagicMock()
        driver.find_elements.side_effect = [[], [blank, existing]]
        driver.execute_script.return_value = "Email Address"

        filled = fill_application_fields(driver, {"email": "ada@example.com"})

        self.assertEqual(filled, ["email"])
        blank.send_keys.assert_called_once_with("ada@example.com")
        existing.send_keys.assert_not_called()

    def test_does_not_fill_while_sign_in_form_is_open(self):
        driver = MagicMock()
        driver.find_elements.return_value = [object()]
        with self.assertRaisesRegex(ValueError, "sign-in form"):
            fill_application_fields(driver, {"email": "ada@example.com"})


if __name__ == "__main__":
    unittest.main()
