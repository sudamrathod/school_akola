frappe.ui.form.on("Student Attendance", {
	setup(frm) {
		school_management.division_query(frm);
	},
	onload(frm) {
		school_management.set_default_year(frm);
	},
	school_class(frm) {
		frm.set_value("division", null);
	},
	refresh(frm) {
		frm.fields_dict.attendance.grid.cannot_add_rows = true;
		if (frm.doc.docstatus === 0) {
			frm.fields_dict.get_students.$input && frm.fields_dict.get_students.$input.addClass("btn-primary");
		}
	},
	get_students(frm) {
		frm.call("get_students").then((r) => {
			frm.refresh_fields();
			frappe.show_alert({ message: __("{0} students loaded", [r.message || 0]), indicator: "green" });
		});
	},
	mark_all_present(frm) {
		(frm.doc.attendance || []).forEach((row) => frappe.model.set_value(row.doctype, row.name, "attendance_status", "Present"));
		frm.refresh_field("attendance");
	},
});
