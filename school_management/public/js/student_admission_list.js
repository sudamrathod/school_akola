frappe.listview_settings["Student Admission"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const map = { Draft: "gray", Submitted: "blue", "Under Review": "orange", Approved: "green", Rejected: "red", Waitlisted: "purple", Enrolled: "green" };
		return [__(doc.status), map[doc.status] || "gray", "status,=," + doc.status];
	},
};
