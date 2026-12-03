// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Student Attendance Summary"] = {
	filters: [
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "division", label: __("Division"), fieldtype: "Link", options: "Division" },
		{ fieldname: "student", label: __("Student"), fieldtype: "Link", options: "Student" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{ fieldname: "below_threshold", label: __("Only Below Minimum %"), fieldtype: "Check" },
	],
};
