frappe.ui.form.on("Fee Payment", {
	setup(frm) {
		frm.set_query("fee_invoice", "allocations", () => ({
			filters: { student: frm.doc.student, docstatus: 1, outstanding_amount: [">", 0] },
		}));
	},
	get_outstanding_invoices(frm) {
		if (!frm.doc.student) return frappe.msgprint(__("Select the Student first"));
		frm.call("get_outstanding_invoices").then(() => frm.refresh_fields());
	},
	paid_amount: (frm) => totals(frm),
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.paid_amount > (frm.doc.refunded_amount || 0)) {
			frm.add_custom_button(__("Refund"), () => frappe.new_doc("Fee Refund", { student: frm.doc.student, fee_payment: frm.doc.name, mode_of_payment: frm.doc.mode_of_payment }), __("Create"));
		}
	},
});
frappe.ui.form.on("Payment Allocation", {
	fee_invoice(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.fee_invoice) return;
		frappe.db.get_value("Fee Invoice", row.fee_invoice, ["outstanding_amount", "due_date"]).then((r) => {
			frappe.model.set_value(cdt, cdn, { invoice_outstanding: r.message.outstanding_amount, due_date: r.message.due_date, allocated_amount: r.message.outstanding_amount });
		});
	},
	allocated_amount: (frm) => totals(frm),
	allocations_remove: (frm) => totals(frm),
});
function totals(frm) {
	const alloc = (frm.doc.allocations || []).reduce((s, r) => s + (r.allocated_amount || 0), 0);
	frm.set_value({ total_allocated: alloc, unallocated_amount: (frm.doc.paid_amount || 0) - alloc });
}
