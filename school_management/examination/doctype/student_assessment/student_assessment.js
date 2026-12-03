frappe.ui.form.on("Student Assessment", {
	setup(frm) {
		frm.set_query("exam_schedule", () => ({ filters: { status: "Marks Entry Open" } }));
	},
	exam_schedule(frm) {
		if (frm.doc.exam_schedule && !(frm.doc.marks || []).length) frm.trigger("get_subjects");
	},
	get_subjects(frm) {
		frm.call("get_subjects").then(() => frm.refresh_field("marks"));
	},
});
