frappe.ui.form.on("Transport Assignment", {
	setup(frm) {
		school_management.enrollment_query(frm);
		frm.set_query("route", () => ({ filters: { is_active: 1 } }));
	},
	refresh(frm) {
		frm.trigger("set_stops");
		if (frm.doc.docstatus === 1 && frm.doc.status === "Active") {
			frm.add_custom_button(__("End Assignment"), () => {
				frappe.prompt({ fieldname: "end_date", fieldtype: "Date", label: __("End Date"), default: frappe.datetime.get_today(), reqd: 1 },
					(v) => frm.call("end_assignment", { end_date: v.end_date }).then(() => frm.reload_doc()));
			});
		}
	},
	student(frm) {
		school_management.fill_enrollment(frm);
	},
	route(frm) {
		frm.set_value("stop", null);
		frm.trigger("set_stops");
	},
	set_stops(frm) {
		if (!frm.doc.route) return;
		frappe.db.get_doc("Transport Route", frm.doc.route).then((r) => {
			frm.route_stops = r.stops || [];
			frm.set_df_property("stop", "options", [""].concat(frm.route_stops.map((s) => s.stop_name)).join("\n"));
		});
	},
	stop(frm) {
		const s = (frm.route_stops || []).find((x) => x.stop_name === frm.doc.stop);
		if (s) frm.set_value({ pickup_time: s.pickup_time, drop_time: s.drop_time, annual_fee: s.fee_amount });
	},
});
