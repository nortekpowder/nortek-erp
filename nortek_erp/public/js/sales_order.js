// Nortek Sales Order additions (Phase 2, Tom Dec 8).
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.fields_dict.items.grid.add_custom_button(__("New Product Code"), () => nortek_new_code(frm));
		}
		if (frm.is_new()) {
			// The number is given on first save; show which one it will be (Tom, Dec 17).
			frappe.xcall("nortek_erp.nortek_production.api.next_so_number").then((next) => {
				if (frm.is_new()) frm.set_intro(__("This order will be {0} when you save it.", [next]), "blue");
			});
		} else if (frm.doc.docstatus < 2) {
			frm.fields_dict.items.grid.add_custom_button(__("Send to Production"), () => nortek_send_to_production(frm));
		}
		// Tom (Dec 22): ship the lines still to ship. Lots are suggested on the shipment, oldest first.
		if (frm.doc.docstatus === 1 && !["Closed", "On Hold", "Completed"].includes(frm.doc.status)
			&& flt(frm.doc.per_delivered) < 100) {
			frm.add_custom_button(__("Ship"), () => {
				frappe.model.open_mapped_doc({
					method: "erpnext.selling.doctype.sales_order.sales_order.make_delivery_note",
					frm: frm,
				});
			}).addClass("btn-primary");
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

// Tom (Dec 17): pick order lines and make a Planned batch ticket for each. Custom colors are ticked to start with.
function nortek_send_to_production(frm) {
	if (frm.is_dirty()) {
		frappe.msgprint(__("Save the order first."));
		return;
	}
	const open = (frm.doc.items || []).filter((r) => !r.nortek_batch_ticket);
	if (!open.length) {
		frappe.msgprint(__("Every line already has a batch ticket."));
		return;
	}
	const picked = new Set((frm.fields_dict.items.grid.get_selected_children() || []).map((r) => r.name));
	const d = new frappe.ui.Dialog({
		title: __("Send to Production"),
		fields: [{
			fieldname: "lines", fieldtype: "MultiCheck", label: __("Lines to make batch tickets for"), columns: 1,
			options: open.map((r) => ({
				label: `${r.idx}. ${r.item_code} (${r.item_name || ""}), ${r.qty} lbs` +
					(r.delivery_date ? `, ${__("due")} ${frappe.datetime.str_to_user(r.delivery_date)}` : ""),
				value: r.name,
				checked: picked.size ? picked.has(r.name) : r.item_group === "Custom Color",
			})),
		}],
		primary_action_label: __("Make batch tickets"),
		primary_action(values) {
			if (!values.lines.length) return;
			frappe.call({
				method: "nortek_erp.nortek_production.api.send_to_production",
				args: { sales_order: frm.doc.name, lines: values.lines },
				freeze: true,
				callback: (r) => {
					d.hide();
					const res = r.message;
					const made = res.made.map((m) => `${m.item_code}: <a href="/app/batch-ticket/${m.batch_ticket}">${m.batch_ticket}</a>`);
					const skipped = res.skipped.map((s) => `${s.item_code}: ${s.reason}`);
					frappe.msgprint({
						title: __("Sent to Production"), indicator: "green",
						message: (made.length ? __("Planned, waiting for a lot number:") + "<br>" + made.join("<br>") : "") +
							(skipped.length ? "<br><br>" + __("Not sent:") + "<br>" + skipped.join("<br>") : ""),
					});
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
}
