// Product Code shows the code only (Tom, Dec 17); the description has its own column.
function nortek_code_link(value, column) {
	if (column.options !== "item_link" || !value) return null;
	const code = frappe.utils.escape_html(value);
	return `<a href="/app/item/${encodeURIComponent(value)}">${code}</a>`;
}

frappe.query_reports["Order Lines"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", default: "Open",
		  options: ["Open", "Past Due", "Needs Batch Ticket", "Drafts", "Shipped", "Cancelled", "All"].join("\n") },
		{ fieldname: "search", label: __("Search SO, customer, PO, code or lot"), fieldtype: "Data" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
	],
	formatter(value, row, column, data, default_formatter) {
		const code = nortek_code_link(value, column);
		if (code) return code;
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "delivery_date" && data && data.left_to_ship > 0 && data.delivery_date
			&& data.delivery_date < frappe.datetime.get_today()) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		if (column.fieldname === "availability" && data && data.availability) {
			const color = { "In Stock": "green", "Out of Stock": "red", Shipped: "gray" }[data.availability];
			value = `<span style="color: var(--${color}-600)">${value}</span>`;
		}
		// Custom order with no lot yet: no batch ticket has been made for it (Tom, Dec 17).
		if (data && data.needs_lot && ["sales_order", "item_code", "lot", "batch_ticket"].includes(column.fieldname)) {
			const text = column.fieldname === "lot" ? __("No lot yet")
				: column.fieldname === "batch_ticket" && !data.batch_ticket ? __("No batch ticket") : value;
			value = `<span style="color: var(--orange-600); font-weight: 600">${text}</span>`;
		}
		return value;
	},
};
