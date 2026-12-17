// Product Code shows the code only (Tom, Dec 17); the description has its own column.
function nortek_code_link(value, column) {
	if (column.options !== "item_link" || !value) return null;
	const code = frappe.utils.escape_html(value);
	return `<a href="/app/item/${encodeURIComponent(value)}">${code}</a>`;
}

frappe.query_reports["Order History"] = {
	formatter(value, row, column, data, default_formatter) {
		return nortek_code_link(value, column) || default_formatter(value, row, column, data);
	},
	filters: [
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "item_code", label: __("Product Code"), fieldtype: "Link", options: "Item" },
		{ fieldname: "lot", label: __("Lot"), fieldtype: "Data" },
		{ fieldname: "po_no", label: __("Customer PO"), fieldtype: "Data" },
		{ fieldname: "sales_order", label: __("SO #"), fieldtype: "Link", options: "Sales Order" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date" },
	],
};
