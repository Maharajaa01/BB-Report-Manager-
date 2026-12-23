"""TL Call Works: 3+ / 5+ / 10+ Mistakes and Action Not Taken, read on the tuition site.

One row per student-month where a single category reached 3 in the month.
Categories are never added together: 1 Attendance + 1 Behaviour + 1 Study is
not 3. Each category is counted on its own:

	test / study / behaviour   Student Mistake Record counts (the tracker rows
	                           graded Incomplete / Fail / Not Done / Discipline / Critical)
	attendance                 Absent + Late days in the month (Attendance Calls)

The action each level demands, and where it is recorded:

	3+    call home        Mistake Record call_done / an Attendance call
	                       covering the count's priority (3 / 6 / 10)
	5+    parent meeting   parents informed, met the staff, photo uploaded
	                       (Mistake Record / Attendance Parent Meeting)
	10+   category review  the Mistake Record's Test / Study / Behaviour review row

The browser picks the categories, works out the band (highest selected
category: 3-4, 5-9, 10+) and what is still owed, so the four sheets share this
one method. Only Active students are listed, under their standard and batch now.

Filters: academic_year (required), month, standard, batch, gender.
"""

import frappe
from frappe.utils import add_months, cint, getdate

from bb_report_manager.api.common import get_month_columns, serialize_columns
from bb_report_manager.api.tuition_promotions import _phone
from bb_report_manager.api.tuition_targets import Context
from bb_report_manager.api.tuition_tl_calls import STUDENT_FIELDS, _student_conditions

THRESHOLDS = (3, 5, 10)
FLOOR = THRESHOLDS[0]
MISTAKE_CATEGORIES = ("test", "study", "behaviour")
# Attendance Calls priorities: a call covers the priority the count was in.
ATTENDANCE_PRIORITIES = (3, 6, 10)

MISTAKE_DOCTYPE = "Student Mistake Record"
MEETING_DOCTYPE = "Attendance Parent Meeting"


def _priority(count):
	return sum(1 for start in ATTENDANCE_PRIORITIES if cint(count) >= start)


@frappe.whitelist()
def get_tl_mistake_actions(filters=None):
	ctx = Context(filters)
	this_month = ctx.today.replace(day=1)
	columns = get_month_columns(ctx.year.start_date, ctx.year.end_date, ctx.filters.month)
	months = [m for m in columns if m["start"] <= ctx.today]

	merged = {}
	if months and ctx.standards:
		values, conditions = _student_conditions(ctx)
		values.update({"start": months[0]["start"], "end": min(getdate(months[-1]["end"]), ctx.today)})
		for r in _mistake_rows(values, conditions):
			merged[(r["student"], r["month_start"])] = r
		for r in _attendance_rows(values, conditions):
			key = (r["student"], r["month_start"])
			if key in merged:
				# Same student-month: keep the mistake side, add the attendance side.
				row = merged[key]
				row["counts"]["attendance"] = r["counts"]["attendance"]
				for k in ("absent", "late", "attendance"):
					row[k] = r[k]
			else:
				merged[key] = r

	rows = list(merged.values())
	for r in rows:
		month_start = getdate(r["month_start"])
		r["month"] = month_start.strftime("%Y-%m")
		r["month_label"] = month_start.strftime("%b %Y")
		r["month_start"] = str(month_start)
		r["missed"] = month_start < this_month
		r["std_label"] = ctx.std_label.get(r["standard"], r["standard"])
		r["mobile"] = _phone(frappe._dict(r))
		for k in ("preferred_mobile_number", "father_mobile_number", "mother_mobile_number", "guardian_mobile_number"):
			r.pop(k, None)

	order = {s.name: i for i, s in enumerate(ctx.standards)}
	rows.sort(key=lambda r: (order.get(r["standard"], 999), (r["student_name"] or "").upper()))
	rows.sort(key=lambda r: r["month"], reverse=True)

	return {
		**ctx.head("tl_mistake_actions", "Mistakes & Actions"),
		"today": str(ctx.today),
		"period": f"{columns[0]['month']} {columns[0]['year']}" if ctx.filters.month and columns else "All months",
		"thresholds": list(THRESHOLDS),
		"columns": serialize_columns(months),
		"standards": [{"key": r["key"], "label": r["label"].upper()} for r in ctx.rows],
		"rows": rows,
	}


def _blank(r):
	return {
		"counts": {"test": 0, "study": 0, "behaviour": 0, "attendance": 0},
		"absent": None,
		"late": None,
		"mistakes": None,
		"attendance": None,
		**r,
	}


def _mistake_rows(values, conditions):
	records = frappe.db.sql(
		f"""
		select r.name as record, r.month_start, r.status as record_status,
			r.test_count, r.study_count, r.behaviour_count,
			r.call_done, r.called_on, r.parents_informed, r.parents_informed_on,
			r.meeting_done, r.meeting_on, r.met_staff, r.meeting_photo,
			{STUDENT_FIELDS}
		from `tab{MISTAKE_DOCTYPE}` r
		join `tabStudent` s on s.name = r.student
		where r.month_start between %(start)s and %(end)s
			and greatest(ifnull(r.test_count, 0), ifnull(r.study_count, 0), ifnull(r.behaviour_count, 0)) >= {FLOOR}
			and {conditions}
		""",
		values,
		as_dict=True,
	)
	if not records:
		return []

	reviewed = {}
	for row in frappe.get_all(
		"Student Mistake Category Item",
		filters={"parenttype": MISTAKE_DOCTYPE, "parent": ("in", [r.record for r in records])},
		fields=["parent", "category", "reviewed"],
	):
		if cint(row.reviewed):
			reviewed.setdefault(row.parent, set()).add((row.category or "").lower())

	out = []
	for r in records:
		counts = {c: cint(r.pop(f"{c}_count")) for c in MISTAKE_CATEGORIES}
		done = reviewed.get(r.record, set())
		out.append(_blank({
			"student": r.student,
			"student_name": r.student_name,
			"standard": r.standard,
			"batch": r.batch,
			"gender": r.gender,
			"father_name": r.father_name,
			"mother_name": r.mother_name,
			"preferred_mobile_number": r.preferred_mobile_number,
			"father_mobile_number": r.father_mobile_number,
			"mother_mobile_number": r.mother_mobile_number,
			"guardian_mobile_number": r.guardian_mobile_number,
			"month_start": str(getdate(r.month_start)),
			"counts": {**counts, "attendance": 0},
			"mistakes": {
				"record": r.record,
				"status": r.record_status,
				"call_done": bool(cint(r.call_done)),
				"called_on": str(r.called_on) if r.called_on else None,
				"informed": bool(cint(r.parents_informed)),
				"informed_on": str(r.parents_informed_on) if r.parents_informed_on else None,
				"meeting_done": bool(cint(r.meeting_done)),
				"meeting_on": str(r.meeting_on) if r.meeting_on else None,
				"photo": bool(r.meeting_photo),
				"reviewed": {c: c in done for c in MISTAKE_CATEGORIES},
			},
		}))
	return out


def _attendance_rows(values, conditions):
	"""Student-months with 3+ Absent / Late days, counted as Attendance Calls counts them."""
	due = frappe.db.sql(
		f"""
		select date_format(a.attendance_date, '%%Y-%%m-01') as month_start,
			count(*) as count, sum(a.status = 'Absent') as absent, sum(a.status = 'Late') as late,
			sum(exists(
				select 1 from `tabParent Call Log Item` i
				where i.reference_name = a.name and i.reference_doctype = 'Student Attendance'
			)) as called,
			{STUDENT_FIELDS}
		from `tabStudent Attendance` a
		join `tabStudent` s on s.name = a.student
		where a.docstatus < 2
			and a.status in ('Absent', 'Late')
			and a.attendance_date between %(start)s and %(end)s
			and {conditions}
		group by a.student, month_start
		having count(*) >= {FLOOR}
		""",
		values,
		as_dict=True,
	)
	if not due:
		return []

	first = min(getdate(d.month_start) for d in due)
	meetings = {
		(m.student, str(getdate(m.month_start))): m
		for m in frappe.get_all(
			MEETING_DOCTYPE,
			filters={
				"student": ("in", list({d.student for d in due})),
				"month_start": ("between", [first, add_months(getdate(values["end"]), 1)]),
			},
			fields=["name", "student", "month_start", "parents_informed", "parents_informed_on",
				"meeting_done", "met_staff", "meeting_photo"],
		)
	}

	out = []
	for d in due:
		month_start = str(getdate(d.month_start))
		m = meetings.get((d.student, month_start))
		count = cint(d.count)
		called = cint(d.called)
		out.append(_blank({
			**{k: d[k] for k in ("student", "student_name", "standard", "batch", "gender", "father_name",
				"mother_name", "preferred_mobile_number", "father_mobile_number", "mother_mobile_number",
				"guardian_mobile_number")},
			"month_start": month_start,
			"counts": {"test": 0, "study": 0, "behaviour": 0, "attendance": count},
			"absent": cint(d.absent),
			"late": cint(d.late),
			"attendance": {
				"meeting": m.name if m else None,
				"called": called,
				# The call covers the priority the count is in now (3 / 6 / 10).
				"call_done": _priority(called) >= _priority(count),
				"informed": bool(m and cint(m.parents_informed)),
				"informed_on": str(m.parents_informed_on) if m and m.parents_informed_on else None,
				"meeting_done": bool(m and cint(m.meeting_done) and m.met_staff),
				"photo": bool(m and m.meeting_photo),
			},
		}))
	return out
