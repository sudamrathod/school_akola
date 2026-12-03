// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Fee Concession Register"] = {
	filters: [
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start() },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "approval_status", label: __("Approval Status"), fieldtype: "Select", options: "\nDraft\nApproved\nCancelled" },
	],
};
