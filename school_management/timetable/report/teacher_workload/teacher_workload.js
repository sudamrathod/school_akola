// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Teacher Workload"] = {
	filters: [
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year", reqd: 1 },
		{ fieldname: "teacher", label: __("Teacher"), fieldtype: "Link", options: "Teacher" },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
	],
};
