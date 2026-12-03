frappe.ui.form.on("Exam Schedule", {
	onload(frm) {
		school_management.set_default_year(frm);
		if (frm.is_new() && !frm.doc.grading_scale) {
			frappe.db.get_single_value("School Settings", "default_grading_scale").then((g) => g && frm.set_value("grading_scale", g));
		}
	},
	setup(frm) {
		frm.set_query("academic_term", () => ({ filters: { academic_year: frm.doc.academic_year } }));
	},
	school_class(frm) {
		if (!frm.doc.school_class || (frm.doc.subjects || []).length) return;
		frappe.db.get_doc("School Class", frm.doc.school_class).then((c) => {
			(c.subjects || []).forEach((s) => frm.add_child("subjects", { subject: s.subject, maximum_marks: 100, passing_marks: 33 }));
			frm.refresh_field("subjects");
		});
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Marks Entry Open") {
			frm.add_custom_button(__("Marks Entry Tool"), () => {
				frappe.route_options = { exam_schedule: frm.doc.name };
				frappe.set_route("Form", "Marks Entry Tool");
			}).addClass("btn-primary");
		}
		frm.add_custom_button(__("Assessments"), () => frappe.set_route("List", "Student Assessment", { exam_schedule: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Results"), () => frappe.set_route("query-report", "Examination Result", { exam_schedule: frm.doc.name }), __("View"));
		if (["Marks Submitted", "Reviewed"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Regenerate Results"), () => frm.call("regenerate_results").then((r) => frappe.show_alert(__("{0} results updated", [r.message]))), __("Actions"));
		}
		frm.add_custom_button(__("Email Timetable to Parents"), () =>
			frappe.call({ method: "school_management.api.notify_exam_timetable", args: { exam_schedule: frm.doc.name } })
				.then((r) => frappe.show_alert(__("Queued for {0} students", [r.message]))), __("Actions"));
	},
});
