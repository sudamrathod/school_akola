// Shared desk helpers for School Management
frappe.provide("school_management");

school_management.division_query = function (frm, division_field = "division", class_field = "school_class") {
	frm.set_query(division_field, () => ({ filters: frm.doc[class_field] ? { school_class: frm.doc[class_field] } : {} }));
};

school_management.set_default_year = function (frm, field = "academic_year") {
	if (frm.is_new() && !frm.doc[field]) {
		frappe.db.get_single_value("School Settings", "current_academic_year").then((y) => y && frm.set_value(field, y));
	}
};

school_management.enrollment_query = function (frm, field = "enrollment") {
	frm.set_query(field, () => ({ filters: { student: frm.doc.student, status: ["in", ["Active", "Promoted"]] } }));
};

school_management.fill_enrollment = function (frm) {
	if (!frm.doc.student) return;
	frappe.db
		.get_value("Student Enrollment", { student: frm.doc.student, status: "Active" }, "name")
		.then((r) => r.message && r.message.name && frm.set_value("enrollment", r.message.name));
};
