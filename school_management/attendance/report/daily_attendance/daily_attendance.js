// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Daily Attendance"] = {
	filters: [
		{ fieldname: "date", label: __("Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "division", label: __("Division"), fieldtype: "Link", options: "Division" },
		{ fieldname: "session", label: __("Session"), fieldtype: "Link", options: "Attendance Session" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nPresent\nAbsent\nLate\nHalf Day\nLeave" },
	],
};
