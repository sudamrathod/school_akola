frappe.ui.form.on("Student Enrollment", {
	setup(frm) {
		school_management.division_query(frm);
		frm.set_query("fee_structure", () => ({
			filters: { academic_year: frm.doc.academic_year, school_class: frm.doc.school_class, docstatus: 1 },
		}));
	},
	onload(frm) {
		school_management.set_default_year(frm);
	},
	school_class(frm) {
		frm.set_value("division", null);
	},
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status === "Active" && frm.doc.fee_structure) {
			frm.add_custom_button(__("Create Fee Invoice"), () => {
				frappe.db.get_doc("Fee Structure", frm.doc.fee_structure).then((fs) => {
					const opts = (fs.instalments || []).map((i) => i.instalment_name);
					const d = new frappe.ui.Dialog({
						title: __("Create Fee Invoice"),
						fields: [
							{ fieldname: "instalment", fieldtype: "Select", label: __("Instalment"), options: [""].concat(opts).join("\n"), reqd: opts.length ? 1 : 0 },
							{ fieldname: "due_date", fieldtype: "Date", label: __("Due Date (if no instalment)") },
						],
						primary_action(v) {
							frappe.call({
								method: "school_management.fees.doctype.fee_invoice.fee_invoice.create_invoice_for_enrollment",
								args: { enrollment: frm.doc.name, instalment: v.instalment, due_date: v.due_date },
								callback(r) {
									d.hide();
									frappe.set_route("Form", "Fee Invoice", r.message);
								},
							});
						},
					});
					d.show();
				});
			}, __("Create"));
		}
	},
});
