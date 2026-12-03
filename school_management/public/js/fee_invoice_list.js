frappe.listview_settings["Fee Invoice"] = {
	add_fields: ["status", "outstanding_amount", "due_date"],
	get_indicator(doc) {
		const map = { Paid: "green", "Partly Paid": "orange", Unpaid: "blue", Overdue: "red", Cancelled: "gray", Draft: "gray" };
		return [__(doc.status), map[doc.status] || "gray", "status,=," + doc.status];
	},
};
