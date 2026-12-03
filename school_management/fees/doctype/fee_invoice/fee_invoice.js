frappe.ui.form.on("Fee Invoice", {
	setup(frm) {
		school_management.enrollment_query(frm);
	},
	student(frm) {
		school_management.fill_enrollment(frm);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.outstanding_amount > 0) {
			frm.add_custom_button(__("Fee Payment"), () => {
				frappe.new_doc("Fee Payment", { student: frm.doc.student, paid_amount: frm.doc.outstanding_amount }).then(() => {
					cur_frm.add_child("allocations", { fee_invoice: frm.doc.name, allocated_amount: frm.doc.outstanding_amount, invoice_outstanding: frm.doc.outstanding_amount, due_date: frm.doc.due_date });
					cur_frm.refresh_field("allocations");
				});
			}, __("Create"));
			frm.add_custom_button(__("Write Off"), () => frappe.new_doc("Fee Write Off", { fee_invoice: frm.doc.name, amount: frm.doc.outstanding_amount }), __("Create"));
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Payments"), () => frappe.set_route("query-report", "Fee Collection", { student: frm.doc.student }), __("View"));
		}
	},
});
frappe.ui.form.on("Fee Invoice Item", {
	amount: (frm, cdt, cdn) => calc(frm, cdt, cdn),
	discount: (frm, cdt, cdn) => calc(frm, cdt, cdn),
	items_remove: (frm) => totals(frm),
});
function calc(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "net_amount", (row.amount || 0) - (row.discount || 0));
	totals(frm);
}
function totals(frm) {
	const items = frm.doc.items || [];
	const total = items.reduce((s, r) => s + (r.amount || 0), 0);
	const disc = items.reduce((s, r) => s + (r.discount || 0), 0);
	frm.set_value({ total_amount: total, discount_amount: disc, grand_total: total - disc, outstanding_amount: total - disc });
}
