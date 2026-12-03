# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time


class TransportRoute(Document):
	def validate(self):
		names, seqs = set(), set()
		for s in sorted(self.stops, key=lambda r: r.sequence):
			if s.stop_name in names:
				frappe.throw(_("Stop {0} is repeated").format(s.stop_name))
			if s.sequence in seqs:
				frappe.throw(_("Sequence {0} is repeated").format(s.sequence))
			names.add(s.stop_name)
			seqs.add(s.sequence)
		ordered = sorted([s for s in self.stops if s.pickup_time], key=lambda r: r.sequence)
		for a, b in zip(ordered, ordered[1:]):
			if get_time(b.pickup_time) < get_time(a.pickup_time):
				frappe.msgprint(_("Pickup time of {0} is earlier than the previous stop {1}").format(b.stop_name, a.stop_name),
					indicator="orange")
		other = frappe.db.get_value("Transport Route", {"vehicle": self.vehicle, "is_active": 1, "name": ("!=", self.name)})
		if other and self.is_active:
			frappe.msgprint(_("Vehicle {0} is also used on route {1}").format(self.vehicle, other), indicator="orange")
