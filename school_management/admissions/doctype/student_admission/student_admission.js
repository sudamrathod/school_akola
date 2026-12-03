frappe.ui.form.on("Student Admission", {
	setup(frm) {
		school_management.division_query(frm, "division", "applying_for_class");
		frm.set_query("fee_structure", () => ({
			filters: { academic_year: frm.doc.academic_year, school_class: frm.doc.applying_for_class, docstatus: 1 },
		}));
	},
	onload(frm) {
		school_management.set_default_year(frm);
	},
	refresh(frm) {
		if (frm.doc.student) {
			frm.add_custom_button(__("Student"), () => frappe.set_route("Form", "Student", frm.doc.student), __("View"));
		}
		if (frm.doc.student_enrollment) {
			frm.add_custom_button(__("Enrollment"), () => frappe.set_route("Form", "Student Enrollment", frm.doc.student_enrollment), __("View"));
		}
		if (frm.doc.status === "Approved" && !frm.doc.division) {
			frm.dashboard.set_headline_alert(__("Select a Division, then use <b>Enroll</b> to create the student and enrollment."), "blue");
		}
	},
});
