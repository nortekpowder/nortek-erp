// Product Code shows the code only (Tom, Dec 17); the description has its own column.
function nortek_code_link(value, column) {
	if (column.options !== "item_link" || !value) return null;
	const code = frappe.utils.escape_html(value);
	return `<a href="/app/item/${encodeURIComponent(value)}">${code}</a>`;
}

frappe.query_reports["Committed to Orders"] = {
	filters: [
		{ fieldname: "item_code", label: __("Product Code"), fieldtype: "Link", options: "Item" },
		{ fieldname: "item_group", label: __("Group"), fieldtype: "Link", options: "Item Group" },
		{ fieldname: "short_only", label: __("Only short (available below 0)"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		const code = nortek_code_link(value, column);
		if (code) return code;
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "available" && data && data.available < 0) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		return value;
	},
};
