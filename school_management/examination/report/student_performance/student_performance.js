// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Student Performance"] = {
	filters: [
		{ fieldname: "student", label: __("Student"), fieldtype: "Link", options: "Student", reqd: 1 },
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
	],
};
