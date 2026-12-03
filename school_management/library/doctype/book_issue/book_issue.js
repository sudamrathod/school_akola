frappe.ui.form.on("Book Issue", {
	setup(frm) {
		frm.set_query("book_copy", () => ({ filters: { status: "Available" } }));
		frm.set_query("member", () => (frm.doc.member_type === "Student" ? { filters: { student_status: "Active" } } : { filters: { status: "Active" } }));
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.status === "Issued") {
			frm.add_custom_button(__("Return"), () => frappe.new_doc("Book Return", { book_issue: frm.doc.name }), __("Create"));
			frm.add_custom_button(__("Renew"), () => frm.call("renew").then(() => frm.reload_doc()));
		}
	},
});
