frappe.query_reports["Empty Lots"] = {
	filters: [],
	onload(report) {
		report.page.add_inner_button(__("Delete these empty lots"), () => {
			const lots = (frappe.query_report.data || []).map((r) => r.lot).filter(Boolean);
			if (!lots.length) {
				frappe.show_alert({ message: __("No empty lots"), indicator: "green" });
				return;
			}
			frappe.confirm(
				__("Delete {0} empty lots? They come off lot lists; their history stays.", [lots.length]),
				() => frappe.xcall("nortek_erp.nortek_stock.stock_hooks.delete_empty_lots", { lots }).then((done) => {
					frappe.show_alert({ message: __("Deleted {0} lots", [done.length]), indicator: "green" });
					frappe.query_report.refresh();
				})
			);
		});
	},
};
