// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Transport Register"] = {
	filters: [
		{ fieldname: "route", label: __("Route"), fieldtype: "Link", options: "Transport Route" },
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "School Vehicle" },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nActive\nEnded", default: "Active" },
	],
};
