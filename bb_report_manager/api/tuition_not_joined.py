"""Admin dashboard: Enquired - Not Joined, read on the tuition site.

Every Student Enquiry Form in the period, split into:

	joined      status Converted, or a submitted Student Admission Form made
	            from the enquiry (submitting one sets the enquiry Converted)
	not joined  everyone else: Open, Follow-up, Lost (or no status)

The not-joined students are listed with their contact details, the last call
from the enquiry's call log and the next follow-up date. An enquiry whose
mobile number belongs to an existing Student is flagged: they may have joined
without the enquiry being marked Converted (or it is a sibling).

Filters: academic_year (required), month, standard, gender -- the same rules as
the Total Enquiry Report, so its totals match. Enquiries have no batch.
"""

import re

import frappe
from frappe.utils import getdate, today

from bb_report_manager.api.common import check_access, get_month_columns, parse_filters
from bb_report_manager.api.tuition import GENDERS, _as_list, _get_academic_year, _require_tuition_site, _year_label

CONVERTED = "Converted"
NOT_JOINED_ORDER = ["Open", "Follow-up", "Lost", "Not set"]


@frappe.whitelist()
def get_admin_not_joined(filters=None):
	check_access()
	_require_tuition_site()
	filters = parse_filters(filters)
	now = getdate(today())
	year = _get_academic_year(filters.academic_year)
	months = get_month_columns(year.start_date, year.end_date, filters.month)

	standards = _standards(filters)
	genders = _as_list(filters.gender) if filters.gender else GENDERS
	enquiries = _enquiries(months, standards, genders) if months and standards else []

	admitted = _admitted({e.name for e in enquiries})
	not_joined = [e for e in enquiries if not _joined(e, admitted)]
	calls = _calls([e.name for e in not_joined])
	students = _students_by_mobile()
	order = {s.name: i for i, s in enumerate(standards)}

	rows = []
	for e in sorted(not_joined, key=lambda e: (str(e.enquiry_date or ""), order.get(e.standard, 999), (e.applicant_name or "").upper())):
		log = calls.get(e.name, [])
		last = log[-1] if log else None
		match = _match(e, students)
		rows.append(
			{
				"enquiry": e.name,
				"applicant_name": e.applicant_name,
				"enquiry_date": e.enquiry_date,
				"standard": e.standard,
				"group": e.subject_group,
				"gender": e.gender,
				"status": e.status or "Not set",
				"source": e.source,
				"father_name": e.father_name,
				"mobile": e.father_number or e.mother_number or e.guardian_number,
				"school": e.school_name,
				"area": e.area,
				"remarks": e.remarks,
				"counselling": e.counselling,
				"parent_response": e.parent_response,
				"next_follow_up_date": (last and last.follow_up_date) or e.next_follow_up_date,
				"calls": len(log),
				"last_call_date": last and last.date,
				"last_call_note": last and last.what_was_the_discussion_in_the_call,
				"days_since": (now - getdate(e.enquiry_date)).days if e.enquiry_date else None,
				"matched_student": match and match.name,
				"matched_student_name": match and match.student_name,
				"matched_standard": match and match.standard,
				# Same name too: most likely this enquiry joined but was never marked Converted.
				"matched_same_name": bool(match and _name_key(match.student_name) == _name_key(e.applicant_name)),
			}
		)

	joined = len(enquiries) - len(not_joined)
	return {
		"report": "admin_not_joined",
		"title": "ENQUIRED - NOT JOINED STUDENTS",
		"academic_year": year.name,
		"academic_year_label": _year_label(year),
		"generated_on": now,
		"today": now,
		"standards": [s.name for s in standards],
		"summary": {
			"enquired": len(enquiries),
			"joined": joined,
			"not_joined": len(not_joined),
			"conversion": round(100.0 * joined / len(enquiries), 1) if enquiries else None,
		},
		# Every standard the filters cover, so a standard where everyone joined still shows.
		"by_standard": [
			{
				"standard": s.name,
				"enquired": sum(1 for e in enquiries if e.standard == s.name),
				"joined": sum(1 for e in enquiries if e.standard == s.name and _joined(e, admitted)),
			}
			for s in standards
			if any(e.standard == s.name for e in enquiries)
		],
		"statuses": NOT_JOINED_ORDER,
		"rows": rows,
	}


def _joined(e, admitted):
	return e.status == CONVERTED or e.name in admitted


def _standards(filters):
	conditions = {"is_active": 1}
	if filters.standard:
		conditions["name"] = ("in", _as_list(filters.standard))
	return frappe.get_all(
		"Standard", filters=conditions, fields=["name", "academic_order"], order_by="academic_order asc, `group` asc"
	)


def _enquiries(months, standards, genders):
	return frappe.db.sql(
		"""
		select e.name, e.enquiry_date, e.status, e.standard, e.gender, e.`group` as subject_group,
			e.applicant_name, e.father_name, e.father_number, e.mother_number, e.guardian_number,
			e.school_name, e.area, e.source, e.remarks, e.next_follow_up_date, e.counselling,
			e.join_pana_vandhurukingala_or_enquiry_pana_vandhurukingala as parent_response
		from `tabStudent Enquiry Form` e
		where e.enquiry_date between %(start)s and %(end)s
			and e.standard in %(standards)s and e.gender in %(genders)s
		""",
		{
			"start": months[0]["start"],
			"end": months[-1]["end"],
			"standards": [s.name for s in standards],
			"genders": genders,
		},
		as_dict=True,
	)


def _admitted(names):
	"""Enquiries that have a submitted admission."""
	if not names:
		return set()
	return set(
		frappe.get_all(
			"Student Admission Form",
			filters={"student_enquiry": ("in", list(names)), "docstatus": 1},
			pluck="student_enquiry",
		)
	)


def _calls(names):
	"""{enquiry: [call log rows, oldest first]}"""
	if not names:
		return {}
	rows = frappe.get_all(
		"Enquiry Call Log",
		filters={"parenttype": "Student Enquiry Form", "parent": ("in", names)},
		fields=["parent", "date", "follow_up_date", "what_was_the_discussion_in_the_call", "idx"],
		order_by="parent asc, idx asc",
	)
	out = {}
	for r in rows:
		out.setdefault(r.parent, []).append(r)
	for log in out.values():
		# By call date where set; rows keep their table order otherwise.
		log.sort(key=lambda r: (str(r.date or ""), r.idx))
	return out


def _digits(number):
	"""Last 10 digits, so '+91 98765 43210' and '9876543210' match."""
	d = re.sub(r"\D", "", number or "")
	return d[-10:] if len(d) >= 10 else ""


def _students_by_mobile():
	students = frappe.get_all(
		"Student",
		fields=[
			"name", "student_name", "standard", "admission_date",
			"father_mobile_number", "mother_mobile_number", "guardian_mobile_number",
		],
		order_by="admission_date desc",
	)
	out = {}
	for s in students:
		for n in (s.father_mobile_number, s.mother_mobile_number, s.guardian_mobile_number):
			if d := _digits(n):
				out.setdefault(d, []).append(s)
	return out


def _match(e, students):
	"""An existing Student sharing a mobile number: prefer the same name, then
	the same standard, then the latest admission."""
	found = {}
	for n in (e.father_number, e.mother_number, e.guardian_number):
		for s in students.get(_digits(n), []):
			found[s.name] = s
	if not found:
		return None
	name = _name_key(e.applicant_name)
	return sorted(
		found.values(),
		key=lambda s: (_name_key(s.student_name) != name, s.standard != e.standard, -(s.admission_date or getdate("1900-01-01")).toordinal()),
	)[0]


def _name_key(name):
	"""'M.Manoj Kumar [C.S]' -> 'MANOJKUMAR' (initials, spacing and staff tags vary between forms)."""
	parts = re.split(r"[\s.]+", re.sub(r"\[.*?\]|\(.*?\)", " ", (name or "").upper()))
	return "".join(p for p in parts if len(p) > 1)
