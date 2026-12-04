// Paste into the browser console on the TARGET site's /desk while logged in as a System Manager.
// Prereq: window.__nk_parts = [base64 chunks...] of the gzip'd bundle produced by make_bundle.py.
// Refuses to run on prod unless window.__nk_prod_ok is set to the site name (prod needs Tom's go-ahead).
(async () => {
	const PROD = "nortekpowder.v.frappe.cloud";
	if (location.hostname === PROD && window.__nk_prod_ok !== PROD) throw new Error("Refusing prod without Tom's go-ahead");
	const bin = Uint8Array.from(atob(window.__nk_parts.join("")), (c) => c.charCodeAt(0));
	const text = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
	const bundle = JSON.parse(text);
	const log = (window.__nk_log = []);
	for (const { doctype, key, records } of bundle) {
		const tally = { doctype, created: 0, updated: 0, unchanged: 0, errors: [] };
		for (let i = 0; i < records.length; i += 100) {
			const body = new URLSearchParams({ doctype, key_field: key, records: JSON.stringify(records.slice(i, i + 100)) });
			const r = await fetch("/api/method/nortek_erp.nortek_migration.api.upsert_batch", {
				method: "POST", headers: { "X-Frappe-CSRF-Token": frappe.csrf_token }, body });
			const j = await r.json();
			if (!r.ok) { tally.errors.push({ batch: i, error: (j.exception || r.status).toString().slice(0, 300) }); continue; }
			for (const k of ["created", "updated", "unchanged"]) tally[k] += j.message[k];
			tally.errors.push(...j.message.errors);
		}
		log.push(tally);
	}
	return JSON.stringify(log.map((t) => ({ ...t, errors: t.errors.length, sample: t.errors.slice(0, 3) })));
})();
