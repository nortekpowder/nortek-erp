// Product Code shows the code only (Tom, Dec 17); the description has its own column.
function nortek_code_link(value, column) {
	if (column.options !== "item_link" || !value) return null;
	const code = frappe.utils.escape_html(value);
	return `<a href="/app/item/${encodeURIComponent(value)}">${code}</a>`;
}

frappe.query_reports["Inventory"] = {
	filters: [
		{ fieldname: "search", label: __("Search code, description, lot, shelf, customer"), fieldtype: "Data" },
		{ fieldname: "item_code", label: __("Product Code"), fieldtype: "Link", options: "Item" },
		{ fieldname: "warehouse", label: __("Shelf Location"), fieldtype: "Link", options: "Warehouse",
		  get_query: () => ({ filters: { is_group: 0 } }) },
	],
	formatter(value, row, column, data, default_formatter) {
		return nortek_code_link(value, column) || default_formatter(value, row, column, data);
	},
};
