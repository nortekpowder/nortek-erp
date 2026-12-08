// "Order History" button on Customer and Item: opens the history report filtered to this record.
["Customer", "Item"].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			if (frm.is_new()) return;
			const filter = doctype === "Customer" ? { customer: frm.doc.name } : { item_code: frm.doc.name };
			frm.add_custom_button(__("Order History"), () => frappe.set_route("query-report", "Order History", filter));
		},
	});
});
