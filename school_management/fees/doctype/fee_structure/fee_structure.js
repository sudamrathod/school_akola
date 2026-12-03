frappe.ui.form.on("Fee Structure", {
	onload(frm) {
		school_management.set_default_year(frm);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Fee Schedule (Bulk Invoices)"), () => {
				frappe.new_doc("Fee Schedule", { academic_year: frm.doc.academic_year, school_class: frm.doc.school_class, fee_structure: frm.doc.name });
			}, __("Create"));
		}
	},
});
frappe.ui.form.on("Fee Structure Item", {
	amount(frm) {
		frm.set_value("total_amount", (frm.doc.items || []).reduce((s, r) => s + (r.amount || 0), 0));
	},
});
