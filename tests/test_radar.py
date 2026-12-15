import unittest
from src.radar import records, normalize, score

class RadarTests(unittest.TestCase):
    def test_records_accepts_list(self):
        self.assertEqual(records([{"project": "A"}, "bad"]), [{"project": "A"}])

    def test_immunefi_fields_are_normalized(self):
        item = normalize({
            "id": "sample", "project": "Sample Project", "maximum_reward": 5000,
            "kyc": False, "technologies": ["Websites and Applications"],
            "tags": {"programType": ["Websites and Applications"], "general": []}
        }, "test source")
        self.assertEqual(item["name"], "Sample Project")
        self.assertEqual(item["reward_numeric"], 5000)
        self.assertFalse(item["kyc"])
        self.assertIn("immunefi.com/bug-bounty/sample/information/", item["url"])

    def test_stale_source_is_penalized(self):
        item = normalize({"project": "Sample", "maximum_reward": 1000}, "test")
        fresh_score, _ = score(item, True)
        stale_score, reasons = score(item, False)
        self.assertLess(stale_score, fresh_score)
        self.assertTrue(any("stale" in reason for reason in reasons))

if __name__ == "__main__":
    unittest.main()
