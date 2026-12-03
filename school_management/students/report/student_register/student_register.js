// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Student Register"] = {
	filters: [
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year" },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "division", label: __("Division"), fieldtype: "Link", options: "Division" },
		{ fieldname: "status", label: __("Enrollment Status"), fieldtype: "Select", options: "\nActive\nPromoted\nTransferred\nWithdrawn", default: "Active" },
	],
};
