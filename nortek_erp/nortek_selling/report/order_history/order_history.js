frappe.query_reports["Order History"] = {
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
