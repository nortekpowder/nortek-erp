"""Parse Nortek product codes into searchable attributes.

Pattern: chemistry letter, gloss digit, surface letter, color letter(s), match number.
Example: S0SW23 = super durable, 5 +/- 3 gloss, smooth, white, 23rd white matched.

Pure Python (no Frappe import) so it can be unit-tested anywhere.
Codes that don't fit return parsed=False and every attribute None. Never guess.
"""

import re
from dataclasses import asdict, dataclass

CHEMISTRY = {
	"S": "Super Durable",
	"P": "Polyester",
	"H": "Hybrid",
	"E": "Epoxy",
	"Q": "Q Series",
	"U": "Urethane",
}

SURFACE = {
	"S": "Smooth",
	"T": "Fine Texture",
	"R": "River Texture",
	"V": "Vein Texture",
	"X": "Multicolor",
	"W": "Wrinkle",
	"M": "Metallic",
}

COLOR = {
	"A": "Silver/Aluminum",
	"B": "Black",
	"C": "Clear",
	"D": "Copper/Bronze",
	"G": "Green",
	"H": "Bronze",
	"K": "Gray",
	"O": "Orange",
	"P": "Pink/Purple",
	"R": "Red",
	"T": "Tan",
	"U": "Blue",
	"W": "White",
	"Y": "Yellow",
	# Legacy two-letter colors, kept as-is per Tom (2026-12-04).
	"BU": "Blue",
	"KA": "Gray/Silver",
}

# Gloss digit -> (nominal, min, max). 0, 2, 6, 9 confirmed by Tom; the others
# follow digit*10+5 +/- 5 (confirmed in the migration plan, Dec 4).
GLOSS = {0: (5, 2, 8), 9: (95, 95, None)}
for _d in range(1, 9):
	GLOSS[_d] = (_d * 10 + 5, _d * 10, _d * 10 + 10)

_PATTERN = re.compile(r"^([A-Z])(\d)([A-Z])(BU|KA|[A-Z])(\d+)$")


@dataclass
class ParsedCode:
	parsed: bool = False
	chemistry: str | None = None
	gloss_digit: int | None = None
	gloss_nominal: int | None = None
	gloss_min: int | None = None
	gloss_max: int | None = None
	surface: str | None = None
	color_family: str | None = None
	match_number: int | None = None

	def as_dict(self):
		return asdict(self)


def parse(code: str | None) -> ParsedCode:
	if not code:
		return ParsedCode()
	m = _PATTERN.match(code.strip().upper())
	if not m:
		return ParsedCode()
	chem, gloss, surf, color, seq = m.groups()
	if surf not in SURFACE or color not in COLOR:
		return ParsedCode()
	nominal, low, high = GLOSS[int(gloss)]
	return ParsedCode(
		parsed=True,
		# Legacy chemistry M (a typo) stays unknown rather than guessed.
		chemistry=CHEMISTRY.get(chem),
		gloss_digit=int(gloss),
		gloss_nominal=nominal,
		gloss_min=low,
		gloss_max=high,
		surface=SURFACE[surf],
		color_family=COLOR[color],
		match_number=int(seq),
	)
