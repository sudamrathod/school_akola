frappe.ui.form.on("Fee Refund", {
	setup(frm) {
		frm.set_query("fee_payment", () => ({ filters: { student: frm.doc.student, docstatus: 1 } }));
		frm.set_query("fee_invoice", () => ({ filters: { student: frm.doc.student, docstatus: 1 } }));
	},
});
