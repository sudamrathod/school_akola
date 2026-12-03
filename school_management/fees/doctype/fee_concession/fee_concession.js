frappe.ui.form.on("Fee Concession", {
	onload(frm) {
		school_management.set_default_year(frm);
	},
});
