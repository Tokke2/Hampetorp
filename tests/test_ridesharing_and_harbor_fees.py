import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RidesharingAndHarborFeeTests(unittest.TestCase):
    def test_ridesharing_is_a_request_type_with_safe_local_draft_guidance(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn('option value="samakning"', source)
        self.assertIn("<h3>Samåkning</h3>", source)
        self.assertIn("personalRows.forEach(function(row){row.hidden=correction||rideShare;});", source)
        self.assertIn("rideShare?\n        [['Resa och samåkningsönskemål','text']]", source)
        self.assertIn("privata kontaktuppgifter", source)
        self.assertIn("ärenden är offentliga", source)
        self.assertIn("Utkastet skickas inte automatiskt", source)

    def test_harbor_prices_are_attributed_and_warned_as_unverified(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("Maringuiden listar 35 kr/dygn", source)
        self.assertIn("har inte kunnat bekräftas som aktuella av hamnägaren", source)
        self.assertIn("https://www.shb-klubb.com/kontakt/", source)
        self.assertNotIn("Hamnavgift cirka 35 kr/dygn", source)
        self.assertNotIn("Hamnavgift:</strong> ca 35 kr/dygn", source)


if __name__ == "__main__":
    unittest.main()
