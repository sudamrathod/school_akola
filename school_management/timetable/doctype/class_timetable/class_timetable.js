frappe.ui.form.on("Class Timetable", {
	setup(frm) {
		school_management.division_query(frm);
		frm.set_query("period", "slots", () => ({ filters: { is_break: 0 } }));
	},
	onload(frm) {
		school_management.set_default_year(frm);
	},
});
