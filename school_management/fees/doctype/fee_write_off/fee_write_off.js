frappe.ui.form.on("Fee Write Off", {
	setup(frm) {
		frm.set_query("fee_invoice", () => ({ filters: { docstatus: 1, outstanding_amount: [">", 0] } }));
	},
});
