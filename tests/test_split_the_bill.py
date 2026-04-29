import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from algorithms import DebtMatcher, MaxCentered
from core import build_algorithm
from models import parse_money_to_cents
from split_the_bill import Spliter
from storage import dumps_bill, loads_bill


class SplitTheBillTests(unittest.TestCase):
    def test_default_algorithm_matches_readme_case(self):
        spliter = Spliter(
            {
                "Alice": {"accounts": ["100", "50"], "weight": "1.5"},
                "Bob": {"accounts": ["80"], "weight": "1"},
                "Charlie": {"accounts": ["70"], "weight": "0.5"},
            },
            show_welcome=False,
        )

        result = spliter.calculate()

        self.assertEqual(result.total_cents, 30000)
        self.assertEqual(result.people["Alice"].payable_amount, 15000)
        self.assertEqual(result.people["Bob"].payable_amount, 10000)
        self.assertEqual(result.people["Charlie"].payable_amount, 5000)
        self.assertEqual(len(result.payments), 1)
        self.assertEqual(str(result.payments[0]), "Bob向Charlie转账20.00元")

    def test_balanced_people_need_no_transfer(self):
        spliter = Spliter(
            {
                "Alice": {"accounts": ["50"], "weight": "1"},
                "Bob": {"accounts": ["50"], "weight": "1"},
            },
            show_welcome=False,
        )

        result = spliter.calculate()

        self.assertEqual(result.payments, [])

    def test_multiple_debtors_match_single_creditor(self):
        spliter = Spliter(
            {
                "Alice": {"accounts": ["100"], "weight": "1"},
                "Bob": {"accounts": ["0"], "weight": "1"},
                "Charlie": {"accounts": ["0"], "weight": "1"},
                "Diana": {"accounts": ["0"], "weight": "1"},
            },
            show_welcome=False,
        )

        result = spliter.calculate()

        self.assertEqual(
            [str(payment) for payment in result.payments],
            [
                "Bob向Alice转账25.00元",
                "Charlie向Alice转账25.00元",
                "Diana向Alice转账25.00元",
            ],
        )

    def test_cent_allocation_has_no_float_error(self):
        spliter = Spliter(
            {
                "p1": {"accounts": ["0.01"], "weight": "1"},
                "p2": {"accounts": ["0.01"], "weight": "2"},
                "p3": {"accounts": ["0.00"], "weight": "1"},
            },
            show_welcome=False,
        )

        result = spliter.calculate()

        self.assertEqual(result.total_cents, 2)
        self.assertEqual(sum(p.payable_amount for p in result.people.values()), 2)
        self.assertEqual(result.payments, [])

    def test_money_rejects_more_than_two_decimal_places(self):
        with self.assertRaises(ValueError):
            parse_money_to_cents("1.234")

    def test_legacy_max_centered_algorithm_is_still_available(self):
        spliter = Spliter(
            {
                "Alice": {"accounts": ["100", "50"], "weight": "1.5"},
                "Bob": {"accounts": ["80"], "weight": "1"},
                "Charlie": {"accounts": ["70"], "weight": "0.5"},
            },
            algo=MaxCentered(),
            show_welcome=False,
        )

        result = spliter.calculate()

        self.assertEqual(
            [str(payment) for payment in result.payments],
            [
                "Bob向Alice转账20.00元",
                "Alice向Charlie转账20.00元",
            ],
        )

    def test_algorithm_factory_keeps_new_algorithm_as_default(self):
        self.assertIsInstance(build_algorithm("debt-matcher"), DebtMatcher)
        self.assertIsInstance(build_algorithm("max-centered"), MaxCentered)

    def test_bill_json_roundtrip(self):
        spliter = Spliter(
            {
                "Alice": {"accounts": ["100", "50"], "weight": "1.5"},
                "Bob": {"accounts": ["80"], "weight": "1"},
            },
            show_welcome=False,
        )

        content = dumps_bill(spliter.people, "max-centered")
        algorithm_name, people = loads_bill(content)

        self.assertEqual(algorithm_name, "max-centered")
        self.assertEqual(list(people), ["Alice", "Bob"])
        self.assertEqual(people["Alice"].accounts, [10000, 5000])
        self.assertEqual(str(people["Alice"].weight), "1.5")


if __name__ == "__main__":
    unittest.main()
