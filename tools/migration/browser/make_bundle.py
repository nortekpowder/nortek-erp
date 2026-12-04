"""Pack transform outputs into base64 gzip chunks for load.js.

Usage: python -I make_bundle.py <transform_out_dir> <bundle_dir>
"""

import base64
import gzip
import json
import sys
from pathlib import Path

ORDER = [("Payment Terms Template", "payment_terms_template", "template_name"),
	("Sales Person", "sales_person", "sales_person_name"), ("Warehouse", "warehouse", "name"),
	("Customer", "customer", "customer_name"), ("Address", "address", "nortek_source_key"),
	("Contact", "contact", "nortek_source_key"), ("Item", "item", "item_code")]

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
bundle = [{"doctype": d, "key": k, "records": json.loads((src / f"{f}.json").read_text())}
	for d, f, k in ORDER if (src / f"{f}.json").exists()]
s = base64.b64encode(gzip.compress(json.dumps(bundle, separators=(",", ":")).encode(), 9)).decode()
parts = [s[i:i + 50000] for i in range(0, len(s), 50000)]
for i, p in enumerate(parts):
	(dst / f"p{i}.txt").write_text(p)
print(len(parts), "chunks")
