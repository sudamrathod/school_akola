// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Library Issue Register"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start() },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "member", label: __("Student"), fieldtype: "Link", options: "Student" },
		{ fieldname: "book", label: __("Book"), fieldtype: "Link", options: "Book" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nIssued\nReturned\nLost" },
		{ fieldname: "overdue_only", label: __("Overdue Only"), fieldtype: "Check" },
	],
};
