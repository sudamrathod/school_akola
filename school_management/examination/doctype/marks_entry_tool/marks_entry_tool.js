// Subject-wise bulk marks entry for one division.
frappe.ui.form.on("Marks Entry Tool", {
	setup(frm) {
		frm.set_query("exam_schedule", () => ({ filters: { status: "Marks Entry Open" } }));
		frm.set_query("division", () => ({ filters: { school_class: frm.exam_class || "" } }));
		frm.set_query("subject", () => ({ query: null, filters: { name: ["in", frm.exam_subjects || []] } }));
	},
	onload(frm) {
		frm.disable_save();
		if (frappe.route_options && frappe.route_options.exam_schedule) {
			frm.set_value("exam_schedule", frappe.route_options.exam_schedule);
			frappe.route_options = null;
		}
	},
	refresh(frm) {
		frm.disable_save();
		frm.fields_dict.students.grid.cannot_add_rows = true;
		frm.add_custom_button(__("Save Marks"), () => save(frm, 0)).addClass("btn-primary");
		frm.add_custom_button(__("Save & Submit Complete"), () => save(frm, 1));
	},
	exam_schedule(frm) {
		frm.set_value({ division: null, subject: null });
		frm.clear_table("students");
		frm.refresh_field("students");
		if (!frm.doc.exam_schedule) return;
		frappe.db.get_doc("Exam Schedule", frm.doc.exam_schedule).then((e) => {
			frm.exam_class = e.school_class;
			frm.exam_subjects = (e.subjects || []).map((s) => s.subject);
		});
	},
	division: (frm) => frm.trigger("get_students"),
	subject: (frm) => frm.trigger("get_students"),
	get_students(frm) {
		if (!(frm.doc.exam_schedule && frm.doc.division && frm.doc.subject)) return;
		frappe.call({
			method: "school_management.examination.doctype.marks_entry_tool.marks_entry_tool.get_students",
			args: { exam_schedule: frm.doc.exam_schedule, division: frm.doc.division, subject: frm.doc.subject },
			callback(r) {
				frm.clear_table("students");
				frm.set_value("maximum_marks", r.message.maximum_marks);
				r.message.students.forEach((s) => frm.add_child("students", s));
				frm.refresh_field("students");
				const locked = r.message.students.filter((s) => s.locked).length;
				if (locked) frappe.show_alert({ message: __("{0} submitted assessments are locked", [locked]), indicator: "orange" });
			},
		});
	},
});
frappe.ui.form.on("Marks Entry Row", {
	obtained_marks(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.obtained_marks > frm.doc.maximum_marks || row.obtained_marks < 0) {
			frappe.msgprint(__("Marks must be between 0 and {0}", [frm.doc.maximum_marks]));
			frappe.model.set_value(cdt, cdn, "obtained_marks", null);
		}
	},
});
function save(frm, submit) {
	frappe.call({
		method: "school_management.examination.doctype.marks_entry_tool.marks_entry_tool.save_marks",
		args: { exam_schedule: frm.doc.exam_schedule, division: frm.doc.division, subject: frm.doc.subject, rows: frm.doc.students, submit },
		freeze: true,
		callback(r) {
			const m = r.message;
			frappe.show_alert({ message: __("Saved {0}, submitted {1}, skipped (locked) {2}", [m.saved, m.submitted, m.skipped]), indicator: "green" });
			frm.trigger("get_students");
		},
	});
}
