// Nortek shipment additions (Phase 5, Tom Dec 22): print the BOL or packing slip, and keep a PDF of each BOL version.
frappe.ui.form.on("Delivery Note", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.is_return) return;
		const print = (format) => {
			const w = window.open(frappe.urllib.get_full_url(
				"/printview?doctype=Delivery%20Note&name=" + encodeURIComponent(frm.doc.name) +
				"&format=" + encodeURIComponent(format) + "&no_letterhead=1&trigger_print=1"));
			if (!w) frappe.msgprint(__("Please allow pop-ups to print."));
		};
		frm.add_custom_button(__("BOL"), () => print("Nortek BOL"), __("Print"));
		frm.add_custom_button(__("Packing Slip"), () => print("Nortek Packing Slip"), __("Print"));
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Save BOL PDF"), () => {
				if (frm.is_dirty()) {
					frappe.msgprint(__("Click Update first so the PDF has your changes."));
					return;
				}
				frappe.call({
					method: "nortek_erp.nortek_shipping.shipment.save_bol",
					args: { delivery_note: frm.doc.name },
					freeze: true,
					freeze_message: __("Saving BOL PDF"),
					callback: (r) => {
						frappe.show_alert({ message: __("Saved {0}", [r.message.file_name]), indicator: "green" });
						frm.reload_doc();
					},
				});
			}, __("Print"));
			if (!frm.doc.nortek_tracking_no && /UPS|FEDEX/i.test(frm.doc.nortek_ship_via || "")) {
				frm.dashboard.set_headline_alert(
					__("No tracking # yet. Type it in Shipping below and click Update when you have it."), "orange");
			}
		} else if (frm.doc.docstatus === 0) {
			frm.set_intro(__("Lots are filled in oldest first when you save. Change a lot or box count before you submit."), "blue");
		}
	},
});
