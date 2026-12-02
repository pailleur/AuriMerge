"""Tests for src/standardise.py (Quality & Privacy - Khalil HAOUARI).
Each test = one cleaning rule. Fake values only (no real customer data).
Run:  python -m unittest tests/test_standardise.py
"""
from pathlib import Path
import sys
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from standardise import (COLUMNS, clean_consent, clean_country, clean_date, clean_email, clean_name,
                         clean_phone, clean_postal_code, clean_tier, display_name, standardise)
from match import validate_customers

ROOT = Path(__file__).resolve().parents[1]


def fake_raw(**changes):
    """One fake raw customer row (13 source columns, as text)."""
    row = {"customer_id": "90001", "first_name": "Jeanne", "last_name": "Testeur", "email": "jeanne.testeur@example.com",
           "phone": "06 12 34 56 78", "birth_date": "1990-05-04", "address": "1 rue du Test", "city": "Testville",
           "postal_code": "75001", "country": "FR", "signup_date": "2024-01-02", "marketing_consent": "true",
           "loyalty_tier": "gold"}
    row.update(changes)
    return row


class NameAndEmailTests(unittest.TestCase):
    def test_german_sharp_s_becomes_ss_so_both_spellings_match(self):
        self.assertEqual(clean_email("dunja.heß@yahoo.fr"), clean_email("DUNJA.HESS@YAHOO.FR"))
        self.assertEqual(clean_name("Heß"), clean_name("HESS"))

    def test_clean_name_is_for_comparing(self):
        self.assertEqual(clean_name("  ROUSSEAU "), "rousseau")
        self.assertEqual(clean_name("Adèle"), "adele")
        self.assertEqual(clean_name("Le   Gall"), "le gall")

    def test_display_name_is_for_showing(self):
        self.assertEqual(display_name("camille"), "Camille")
        self.assertEqual(display_name("LE GALL"), "Le Gall")
        self.assertEqual(display_name("adèle"), "Adèle")          # accents kept for display

    def test_email_spaces_and_case(self):
        self.assertEqual(clean_email(" Jeanne.Testeur@Example.COM "), "jeanne.testeur@example.com")


class PhoneTests(unittest.TestCase):
    def test_all_source_formats_become_e164(self):
        for value in ["06 12 34 56 78", "06.12.34.56.78", "0612345678", "+33 6 12 34 56 78",
                      "+33612345678", "0033612345678"]:
            self.assertEqual(clean_phone(value, "FR"), "+33612345678", value)

    def test_local_number_without_country_is_emptied(self):
        self.assertEqual(clean_phone("06 12 34 56 78", ""), "")    # we never guess the country

    def test_invalid_or_missing_phone_is_emptied(self):
        self.assertEqual(clean_phone("12", "FR"), "")
        self.assertEqual(clean_phone("", "FR"), "")


class DateTests(unittest.TestCase):
    def test_the_four_source_formats(self):
        self.assertEqual(clean_date("1991-03-08"), "1991-03-08")
        self.assertEqual(clean_date("1991/03/08"), "1991-03-08")
        self.assertEqual(clean_date("08/03/1991"), "1991-03-08")   # "/" = day/month
        self.assertEqual(clean_date("03-08-1991"), "1991-03-08")   # "-" = month-day

    def test_impossible_or_unknown_dates_are_emptied(self):
        self.assertEqual(clean_date("31/02/1990"), "")
        self.assertEqual(clean_date("March 1990"), "")
        self.assertEqual(clean_date(""), "")


class CodeTests(unittest.TestCase):
    def test_french_postal_code_gets_its_zero_back(self):
        self.assertEqual(clean_postal_code("1276", "FR"), "01276")
        self.assertEqual(clean_postal_code("75001", "FR"), "75001")
        self.assertEqual(clean_postal_code("1276", "BE"), "")      # 4 digits outside France: not a 5-digit code

    def test_country_spellings(self):
        for value in ["FR", "fr", "France", "FRA", " france "]:
            self.assertEqual(clean_country(value), "FR")
        self.assertEqual(clean_country("Allemagne"), "DE")
        self.assertEqual(clean_country("Atlantis"), "")

    def test_consent_is_never_invented(self):
        self.assertEqual(clean_consent("TRUE"), "true")
        self.assertEqual(clean_consent("false"), "false")
        self.assertEqual(clean_consent("yes"), "")

    def test_loyalty_tier(self):
        self.assertEqual(clean_tier("Platinium"), "platinum")
        self.assertEqual(clean_tier("GOLD "), "gold")
        self.assertEqual(clean_tier("diamond"), "")


class FileTests(unittest.TestCase):
    def test_exact_copies_are_removed_and_output_follows_the_contract(self):
        raw = pd.DataFrame([fake_raw(), fake_raw(), fake_raw(customer_id="90002", email="other@example.com")])
        out, report = standardise(raw)
        self.assertEqual(len(out), 2)
        self.assertEqual(list(out.columns), COLUMNS)
        self.assertFalse((out == "nan").any().any())
        validate_customers(out)                                     # Selim's input checks must accept it

    def test_same_id_with_different_values_stops(self):
        raw = pd.DataFrame([fake_raw(), fake_raw(email="changed@example.com")])
        with self.assertRaises(ValueError):
            standardise(raw)

    def test_real_file_gives_1233_customers_accepted_by_match(self):
        raw = pd.read_csv(ROOT / "data" / "raw" / "customers.csv", dtype=str, keep_default_na=False)
        out, _ = standardise(raw)
        self.assertEqual(len(out), 1233)
        self.assertTrue(out["customer_id"].is_unique)
        validate_customers(out)


if __name__ == "__main__":
    unittest.main()
