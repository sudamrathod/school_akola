# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from school_management.utils import safe_sendmail, validate_division_class


class ClassTimetable(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		if self.effective_to and getdate(self.effective_to) < getdate(self.effective_from):
			frappe.throw(_("Effective To cannot be before Effective From"))
		self.validate_internal_conflicts()

	def validate_internal_conflicts(self):
		class_slots, teacher_slots, room_slots = {}, {}, {}
		for s in self.slots:
			if frappe.db.get_value("Period", s.period, "is_break"):
				frappe.throw(_("Row {0}: {1} is a break period").format(s.idx, s.period))
			key = (s.weekday, s.period)
			if key in class_slots:
				frappe.throw(_("Row {0}: {1} {2} is already used in row {3}").format(s.idx, s.weekday, s.period, class_slots[key]))
			class_slots[key] = s.idx
			if (s.teacher, *key) in teacher_slots:
				frappe.throw(_("Row {0}: teacher {1} is double-booked").format(s.idx, s.teacher_name or s.teacher))
			teacher_slots[(s.teacher, *key)] = s.idx
			if s.room:
				if (s.room, *key) in room_slots:
					frappe.throw(_("Row {0}: room {1} is double-booked").format(s.idx, s.room))
				room_slots[(s.room, *key)] = s.idx

	def before_submit(self):
		self.validate_external_conflicts()

	def get_overlapping_timetables(self):
		"""Submitted timetables (other divisions) whose effective range overlaps this one."""
		far = "9999-12-31"
		return frappe.db.sql(
			"""select name, division from `tabClass Timetable`
			where docstatus = 1 and name != %(name)s and academic_year = %(year)s
			and effective_from <= %(to)s and ifnull(effective_to, %(far)s) >= %(from)s""",
			{"name": self.name, "year": self.academic_year, "from": self.effective_from,
				"to": self.effective_to or far, "far": far},
			as_dict=True,
		)

	def validate_external_conflicts(self):
		others = self.get_overlapping_timetables()
		same_div = [o.name for o in others if o.division == self.division and o.name != self.amended_from]
		if same_div:
			frappe.throw(_("Division {0} already has an active timetable {1} for these dates. Set its Effective To date first.").format(
				self.division, same_div[0]))
		other_names = [o.name for o in others if o.division != self.division]
		if not other_names:
			return
		booked = frappe.get_all("Timetable Slot", filters={"parent": ("in", other_names), "parenttype": "Class Timetable"},
			fields=["parent", "weekday", "period", "teacher", "teacher_name", "room"])
		teacher_map = {(b.teacher, b.weekday, b.period): b for b in booked}
		room_map = {(b.room, b.weekday, b.period): b for b in booked if b.room}
		for s in self.slots:
			b = teacher_map.get((s.teacher, s.weekday, s.period))
			if b:
				frappe.throw(_("Row {0}: teacher {1} is already teaching on {2} {3} in {4}").format(
					s.idx, s.teacher_name or s.teacher, s.weekday, s.period, b.parent), title=_("Timetable Conflict"))
			if s.room:
				b = room_map.get((s.room, s.weekday, s.period))
				if b:
					frappe.throw(_("Row {0}: room {1} is already booked on {2} {3} in {4}").format(
						s.idx, s.room, s.weekday, s.period, b.parent), title=_("Timetable Conflict"))

	def on_submit(self):
		teachers = {s.teacher for s in self.slots}
		emails = [e for e in frappe.get_all("Teacher", filters={"name": ("in", list(teachers))}, pluck="email") if e]
		if emails:
			safe_sendmail(recipients=emails, subject=_("Timetable updated: {0}").format(self.division),
				message=_("A new timetable for {0} is effective from {1}.").format(self.division, frappe.format(self.effective_from, "Date")),
				reference_doctype=self.doctype, reference_name=self.name)
