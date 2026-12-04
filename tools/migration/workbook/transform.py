"""CLI wrapper: python -I tools/migration/workbook/transform.py <workbook.xlsx> <out_dir>"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from nortek_erp.nortek_migration.workbook import build, clean_phone, clean_website, main  # noqa: E402,F401

if __name__ == "__main__":
	main(sys.argv)
