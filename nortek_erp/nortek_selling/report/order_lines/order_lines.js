frappe.query_reports["Order Lines"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", default: "Open",
		  options: ["Open", "Past Due", "Drafts", "Shipped", "Cancelled", "All"].join("\n") },
		{ fieldname: "search", label: __("Search SO, customer, PO, code or lot"), fieldtype: "Data" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "delivery_date" && data && data.left_to_ship > 0 && data.delivery_date
			&& data.delivery_date < frappe.datetime.get_today()) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		if (column.fieldname === "availability" && data && data.availability) {
			const color = { "In Stock": "green", "Out of Stock": "red", Shipped: "gray" }[data.availability];
			value = `<span style="color: var(--${color}-600)">${value}</span>`;
		}
		return value;
	},
};
