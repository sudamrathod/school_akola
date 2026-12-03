// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Monthly Attendance"] = {
	filters: [
		{ fieldname: "month", label: __("Month"), fieldtype: "Select", options: "January\nFebruary\nMarch\nApril\nMay\nJune\nJuly\nAugust\nSeptember\nOctober\nNovember\nDecember", reqd: 1 },
		{ fieldname: "year", label: __("Year"), fieldtype: "Int", reqd: 1 },
		{ fieldname: "academic_year", label: __("Academic Year"), fieldtype: "Link", options: "Academic Year", reqd: 1 },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class", reqd: 1 },
		{ fieldname: "division", label: __("Division"), fieldtype: "Link", options: "Division" },
	],
	onload(report) {
		const d = new Date();
		report.set_filter_value({ month: d.toLocaleString("en-US", { month: "long" }), year: d.getFullYear() });
	},
};
