// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Admission Register"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start() },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nSubmitted\nUnder Review\nApproved\nRejected\nWaitlisted\nEnrolled" },
		{ fieldname: "applying_for_class", label: __("Class Applied"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
	],
};
