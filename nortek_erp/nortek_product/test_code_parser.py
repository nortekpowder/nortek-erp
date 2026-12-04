import unittest

from nortek_erp.nortek_product.code_parser import parse


class TestCodeParser(unittest.TestCase):
	def test_examples_from_tom(self):
		p = parse("S9SW1")
		self.assertTrue(p.parsed)
		self.assertEqual(
			(p.chemistry, p.gloss_nominal, p.gloss_min, p.gloss_max, p.surface, p.color_family, p.match_number),
			("Super Durable", 95, 95, None, "Smooth", "White", 1),
		)
		p = parse("S0SW23")
		self.assertEqual((p.gloss_nominal, p.gloss_min, p.gloss_max, p.match_number), (5, 2, 8, 23))

	def test_gloss_digits(self):
		self.assertEqual(parse("P2SB1").gloss_nominal, 25)
		self.assertEqual((parse("P6SB1").gloss_min, parse("P6SB1").gloss_max), (60, 70))
		self.assertEqual(parse("P8SB1").gloss_nominal, 85)

	def test_surfaces_and_chemistries(self):
		self.assertEqual(parse("E0RK231").surface, "River Texture")
		self.assertEqual(parse("P5VA10").surface, "Vein Texture")
		self.assertEqual(parse("U1TK64").chemistry, "Urethane")
		self.assertEqual(parse("h1st130").chemistry, "Hybrid")

	def test_legacy_codes(self):
		self.assertEqual(parse("P7SBU42").color_family, "Blue")
		self.assertEqual(parse("P4SKA34").color_family, "Gray/Silver")
		p = parse("M8SU107")
		self.assertTrue(p.parsed)
		self.assertIsNone(p.chemistry)

	def test_non_matching_codes_stay_blank(self):
		for code in ["S2SD432-N", "PPC-107SDWB-0125N", "CUSTOM", "BLENDING FEE", "P8ST14.", "", None, "C5602"]:
			p = parse(code)
			self.assertFalse(p.parsed, code)
			self.assertIsNone(p.chemistry)
			self.assertIsNone(p.gloss_nominal)


if __name__ == "__main__":
	unittest.main()
