frappe.ui.form.on("Fee Schedule", {
	setup(frm) {
		school_management.division_query(frm);
		frm.set_query("fee_structure", () => ({ filters: { academic_year: frm.doc.academic_year, school_class: frm.doc.school_class, docstatus: 1 } }));
	},
	refresh(frm) {
		frm.trigger("fee_structure");
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Invoices"), () => frappe.set_route("List", "Fee Invoice", { fee_schedule: frm.doc.name }), __("View"));
		}
	},
	fee_structure(frm) {
		if (!frm.doc.fee_structure) return;
		frappe.db.get_doc("Fee Structure", frm.doc.fee_structure).then((fs) => {
			const opts = (fs.instalments || []).map((i) => i.instalment_name);
			frm.set_df_property("instalment", "options", [""].concat(opts).join("\n"));
			frm.set_df_property("instalment", "reqd", opts.length ? 1 : 0);
			frm.fs_instalments = fs.instalments || [];
		});
	},
	instalment(frm) {
		const row = (frm.fs_instalments || []).find((i) => i.instalment_name === frm.doc.instalment);
		if (row) frm.set_value("due_date", row.due_date);
	},
});
