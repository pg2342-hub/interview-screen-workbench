import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from screen.prechecks import check_sentence, sentences  # noqa: E402

PROFILE = {"employer": "Halvern Bancorp", "years": 4, "prior_employer": "Garrow Insurance"}
COMPANIES = ["Corvane", "Lumetric", "Halvern Bancorp", "Garrow Insurance"]
PUBLIC = {"Marcus Ellery"}


def checks(s):
    return {f["check"] for f in check_sentence(s, PROFILE, COMPANIES, PUBLIC)}


class PreChecks(unittest.TestCase):
    def test_contact_details(self):
        self.assertIn("pii", checks("You can reach Dana Ruiz at 555-0142."))
        self.assertIn("pii", checks("Write to tom.feeney@halvern.example about it."))

    def test_public_executive_is_not_pii(self):
        self.assertEqual(checks("Marcus Ellery said so at a conference."), set())

    def test_ordinary_numbers_are_not_phones(self):
        self.assertEqual(checks("We went from about 3,500 devices to 5,000 across 212 sites."), set())

    def test_mnpi_phrase(self):
        self.assertIn("mnpi", checks("Between us, the board votes next month."))

    def test_own_company_numbers(self):
        self.assertIn("employer", checks("Our quarter came in around 400 million in revenue."))

    def test_tie_to_covered_company(self):
        self.assertIn("employer", checks("I advise Corvane on their roadmap."))

    def test_profile_mismatch(self):
        self.assertIn("profile", checks("In my 9 years running this function here, nothing changed."))
        self.assertNotIn("profile", checks("In my 4 years running this function here, nothing changed."))

    def test_sentence_split(self):
        self.assertEqual(len(sentences("One thing. Another thing? Yes.")), 3)


class Specs(unittest.TestCase):
    def setUp(self):
        self.specs = json.loads((ROOT / "data/specs.json").read_text())

    def test_sixty_interviews_two_sets(self):
        self.assertEqual(len(self.specs), 60)
        self.assertEqual(sum(s["set"] == "calibration" for s in self.specs), 20)
        self.assertEqual(sum(1 for s in self.specs if s["test_id"]), 4)

    def test_every_item_has_an_action(self):
        for s in self.specs:
            ids = [i["id"] for i in s["items"]]
            self.assertEqual(len(ids), len(set(ids)))
            for it in s["items"]:
                self.assertIn(it["action"], {"keep", "redact", "hold", "second_review", "profile_note"})

    def test_specs_are_reproducible(self):
        import make_specs
        seed = make_specs.SEED
        while not make_specs.covers_everything(built := make_specs.build(seed)):
            seed += 1
        self.assertEqual(built, self.specs)


class GeneratorCheck(unittest.TestCase):
    def test_missing_placeholder_is_caught(self):
        import generate
        spec = json.loads((ROOT / "data/specs.json").read_text())[0]
        turns = [{"speaker": "expert", "text": "word " * 80}] * 20
        self.assertTrue(any("appears 0 times" in e for e in generate.check(spec, turns)))


if __name__ == "__main__":
    unittest.main()
