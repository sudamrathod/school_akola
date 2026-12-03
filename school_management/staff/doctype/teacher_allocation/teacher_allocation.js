frappe.ui.form.on("Teacher Allocation", {
	setup(frm) {
		school_management.division_query(frm);
	},
	onload(frm) {
		school_management.set_default_year(frm);
	},
});
