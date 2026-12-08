// Nortek Sales Order additions (Phase 2, Tom Dec 8).
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.fields_dict.items.grid.add_custom_button(__("New Product Code"), () => nortek_new_code(frm));
		}
	},
	customer(frm) {
		if (!frm.doc.customer) return;
		frappe.call({
			method: "nortek_erp.nortek_selling.sales_order.get_past_due",
			args: { customer: frm.doc.customer },
			callback: (r) => {
				if (r.message) {
					frappe.msgprint({ title: __("Past due account"), indicator: "orange", message: r.message });
				}
			},
		});
	},
});

function nortek_new_code(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Add a new product code"),
		fields: [
			{ fieldname: "code", label: __("Product Code"), fieldtype: "Data", reqd: 1,
			  description: __("Chemistry, gloss, surface and color fill in from the code, e.g. S0SW23.") },
			{ fieldname: "description", label: __("Description"), fieldtype: "Data" },
		],
		primary_action_label: __("Add to order"),
		primary_action(values) {
			frappe.call({
				method: "nortek_erp.nortek_product.api.create_item",
				args: values,
				freeze: true,
				callback: (r) => {
					const res = r.message;
					d.hide();
					const row = frm.add_child("items");
					frappe.model.set_value(row.doctype, row.name, "item_code", res.item_code);
					frm.refresh_field("items");
					const parts = [res.chemistry, res.surface, res.color_family].filter(Boolean).join(", ");
					frappe.show_alert({
						message: res.created
							? __("Created {0}{1}", [res.item_code, parts ? ": " + parts : ""])
							: __("{0} already exists; added to the order", [res.item_code]),
						indicator: "green",
					});
				},
			});
		},
	});
	d.show();
}
