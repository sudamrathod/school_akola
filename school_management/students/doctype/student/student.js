frappe.ui.form.on("Student", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Enrollments"), () => frappe.set_route("List", "Student Enrollment", { student: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Fee Invoices"), () => frappe.set_route("List", "Fee Invoice", { student: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Results"), () => frappe.set_route("List", "Student Result", { student: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Attendance Report"), () =>
			frappe.set_route("query-report", "Student Attendance Summary", { student: frm.doc.name }), __("View"));
		if (frm.doc.student_status === "Active") {
			frm.add_custom_button(__("Withdraw / Transfer"), () => school_management.withdraw_dialog(frm), __("Actions"));
			frm.add_custom_button(__("Mark Alumni"), () => school_management.withdraw_dialog(frm, "Alumni"), __("Actions"));
		}
		frappe.call({
			method: "school_management.api.get_current_enrollment",
			args: { student: frm.doc.name },
			callback(r) {
				if (r.message) {
					const e = r.message;
					frm.dashboard.set_headline(
						__("Currently in {0} / {1} ({2}), Roll No. {3}", [e.school_class, e.division, e.academic_year, e.roll_number || "-"])
					);
				}
			},
		});
	},
});

school_management.withdraw_dialog = function (frm, status) {
	const d = new frappe.ui.Dialog({
		title: status === "Alumni" ? __("Mark as Alumni") : __("Withdraw / Transfer Student"),
		fields: [
			{ fieldname: "new_status", fieldtype: "Select", label: __("New Status"), options: "Withdrawn\nAlumni\nInactive", default: status || "Withdrawn", reqd: 1 },
			{ fieldname: "leaving_date", fieldtype: "Date", label: __("Leaving Date"), default: frappe.datetime.get_today(), reqd: 1 },
			{ fieldname: "tc_number", fieldtype: "Data", label: __("Transfer Certificate No."), depends_on: "eval:doc.new_status=='Withdrawn'" },
			{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		],
		primary_action_label: __("Confirm"),
		primary_action(values) {
			frappe.call({
				method: "school_management.students.doctype.student.student.withdraw_student",
				args: { student: frm.doc.name, ...values },
				freeze: true,
				callback() {
					d.hide();
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
};
