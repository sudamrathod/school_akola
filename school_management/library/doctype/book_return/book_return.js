frappe.ui.form.on("Book Return", {
	setup(frm) {
		frm.set_query("book_issue", () => ({ filters: { docstatus: 1, status: "Issued" } }));
	},
});
