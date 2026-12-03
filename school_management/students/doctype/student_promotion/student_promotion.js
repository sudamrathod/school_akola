frappe.ui.form.on("Student Promotion", {
	setup(frm) {
		school_management.division_query(frm, "from_division", "from_class");
		school_management.division_query(frm, "to_division", "to_class");
	},
	from_class(frm) {
		if (frm.doc.from_class) {
			frappe.db.get_value("School Class", frm.doc.from_class, "next_class").then((r) => {
				if (r.message && r.message.next_class && !frm.doc.to_class) frm.set_value("to_class", r.message.next_class);
			});
		}
	},
	get_students(frm) {
		if (!frm.doc.from_academic_year || !frm.doc.from_class) {
			frappe.msgprint(__("Select From Academic Year and From Class"));
			return;
		}
		frm.call("get_students").then(() => frm.refresh_field("students"));
	},
});
