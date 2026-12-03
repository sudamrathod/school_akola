// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Outstanding Fees"] = {
	filters: [
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "due_date", label: __("Due On or Before"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "student", label: __("Student"), fieldtype: "Link", options: "Student" },
	],
};
