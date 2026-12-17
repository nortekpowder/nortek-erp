// Batch Ticket buttons (Tom, Dec 15). Lot numbers are typed in by hand; nothing here assigns one.
frappe.ui.form.on("Batch Ticket", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status === "Complete") return;
		const open = (frm.doc.steps || []).find((r) => r.started_at && !r.stopped_at);
		if (open) {
			frm.add_custom_button(__("Stop {0}", [open.step]), () => stop_step(frm, open), null).addClass("btn-primary");
		} else if (frm.doc.status === "Grinding") {
			frm.add_custom_button(__("Complete and put into stock"), () => complete(frm)).addClass("btn-primary");
		} else {
			const next = { Planned: "Mixing", Mixing: "QC", QC: "Extruding", Extruding: "Grinding" }[frm.doc.status];
			frm.add_custom_button(__("Start {0}", [next]), () => start_step(frm, next)).addClass("btn-primary");
		}
	},
});

function last_row(frm) {
	const steps = frm.doc.steps || [];
	return steps[steps.length - 1];
}

function start_step(frm, step) {
	const last = last_row(frm);
	frappe.prompt([
		{ fieldname: "crew", fieldtype: "Data", label: __("Worked By"), default: last ? last.crew : "" },
		{ fieldname: "start_weight", fieldtype: "Float", label: __("Starting Weight (lbs)"),
			default: last ? last.finish_weight : frm.doc.planned_qty },
	], (v) => call(frm, "start_step", v), __("Start {0}", [step]), __("Start"));
}

function stop_step(frm, row) {
	const fields = [
		{ fieldname: "finish_weight", fieldtype: "Float", label: __("Finish Weight (lbs)"), reqd: 1 },
		{ fieldname: "crew", fieldtype: "Data", label: __("Worked By"), default: row.crew },
		{ fieldname: "notes", fieldtype: "Small Text", label: __("Notes") },
	];
	if (row.step === "QC") {
		fields.push({ fieldname: "qc_result", fieldtype: "Select", label: __("QC Result"), options: "\nPass\nFail",
			reqd: 1, default: frm.doc.qc_result });
	}
	frappe.prompt(fields, (v) => call(frm, "stop_step", v), __("Stop {0}", [row.step]), __("Stop"));
}

function complete(frm) {
	frappe.prompt([
		{ fieldname: "lot_no", fieldtype: "Data", label: __("Lot Number"), reqd: 1, default: frm.doc.lot_no,
			description: __("From the lot program. Typed in by hand.") },
		{ fieldname: "warehouse", fieldtype: "Link", options: "Warehouse", label: __("Shelf Location"), reqd: 1,
			default: frm.doc.warehouse, get_query: () => ({ filters: { is_group: 0 } }) },
		{ fieldname: "box_size", fieldtype: "Float", label: __("Box Size (lbs)"), reqd: 1,
			default: frm.doc.box_size || 50 },
	], (v) => call(frm, "complete", v), __("Complete batch"), __("Put into stock"));
}

function call(frm, method, args) {
	frm.call(method, args).then(() => frm.reload_doc());
}
