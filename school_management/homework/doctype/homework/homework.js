frappe.ui.form.on("Homework", {
	setup(frm) {
		school_management.division_query(frm);
	},
	onload(frm) {
		school_management.set_default_year(frm);
		if (frm.is_new() && !frm.doc.teacher) {
			frappe.db.get_value("Teacher", { user_id: frappe.session.user }, "name").then((r) => r.message && r.message.name && frm.set_value("teacher", r.message.name));
		}
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Submissions"), () => frappe.set_route("List", "Homework Submission", { homework: frm.doc.name }), __("View"));
		}
	},
});
