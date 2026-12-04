// Expands the compact bundle from make_bundle.py back into upsert records.
function nkExpand(bundle) {
	const cust = bundle.find((s) => s.d === "Customer");
	const names = cust.rows.map((r) => r[cust.cols.indexOf("customer_name")]);
	return bundle.map((s) => ({
		doctype: s.d, key: s.k,
		records: s.rows.map((row) => {
			const r = structuredClone(s.c);
			s.cols.forEach((c, i) => { if (row[i] !== null) r[c] = row[i]; });
			if ("_c" in r) {
				const n = names[r._c];
				r.nortek_source_key = `wb:${n}:${r._k}`;
				r.links = [{ link_doctype: "Customer", link_name: n }];
				if (s.d === "Address" && !r.address_title) r.address_title = n;
				delete r._c; delete r._k;
			}
			if (s.d === "Warehouse") r.name = `${r.warehouse_name} - NPCL`;
			return r;
		}),
	}));
}
if (typeof module !== "undefined") module.exports = nkExpand;
