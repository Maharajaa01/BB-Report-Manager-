"""TL Call Works: Parent Meeting Not Done, read on the tuition site.

The academy calls the parents in once a student reaches 5 in a month on
either of two counts, and the meeting is on file when the staff tick
"Parents Met the Staff" (meeting_done):

	mistakes    5+ Test, Study or Behaviour mistakes in the month: the Student
	            Mistake Record has meeting_required set.
	attendance  5+ Absent / Late days in the month: an Attendance Parent
	            Meeting is due (the record may not exist yet if nobody opened it).

Every such meeting in the period still without meeting_done is listed, with
whether the parents have at least been informed. A month already over is
"missed"; the current month is still "pending".

Only Active students are listed: a meeting with a discontinued student is no
longer anyone's work. Standard / batch are the student's now, so a row lands
under the class the TL handles today.

Filters: academic_year (required), month, standard, batch, gender -- the same
as the other TL sheets.
"""

from collections import Counter

import frappe
from frappe.utils import add_months, cint, date_diff, getdate

from bb_report_manager.api.common import get_month_columns, serialize_columns
from bb_report_manager.api.tuition import _as_list
from bb_report_manager.api.tuition_promotions import _phone
from bb_report_manager.api.tuition_targets import Context

THRESHOLD = 5
MISTAKES = "mistakes"
ATTENDANCE = "attendance"
MISTAKE_DOCTYPE = "Student Mistake Record"
MEETING_DOCTYPE = "Attendance Parent Meeting"
CATEGORIES = ("test", "study", "behaviour")

STUDENT_FIELDS = """
	s.name as student, s.student_name, s.standard, s.current_batch as batch, s.gender,
	s.father_name, s.mother_name, s.preferred_mobile_number, s.father_mobile_number,
	s.mother_mobile_number, s.guardian_mobile_number
"""


@frappe.whitelist()
def get_tl_meeting_not_done(filters=None):
	ctx = Context(filters)
	this_month = ctx.today.replace(day=1)
	columns = get_month_columns(ctx.year.start_date, ctx.year.end_date, ctx.filters.month)
	# Months still to come have nothing due yet.
	months = [m for m in columns if m["start"] <= ctx.today]

	rows = []
	if months and ctx.standards:
		values, conditions = _student_conditions(ctx)
		values.update({"start": months[0]["start"], "end": min(getdate(months[-1]["end"]), ctx.today)})
		rows = _mistake_meetings(values, conditions) + _attendance_meetings(values, conditions)

	for r in rows:
		month_start = getdate(r["month_start"])
		r["month"] = month_start.strftime("%Y-%m")
		r["month_label"] = month_start.strftime("%b %Y")
		r["std_label"] = ctx.std_label.get(r["standard"], r["standard"])
		r["missed"] = month_start < this_month
		r["informed"] = bool(cint(r.pop("parents_informed", 0)))
		r["mobile"] = _phone(frappe._dict(r))
		r["days_waiting"] = date_diff(ctx.today, r["informed_on"]) if r["informed"] and r.get("informed_on") else None
		for k in ("preferred_mobile_number", "father_mobile_number", "mother_mobile_number", "guardian_mobile_number"):
			r.pop(k, None)
		r["month_start"] = str(month_start)

	order = {s.name: i for i, s in enumerate(ctx.standards)}
	# Newest month first; within a month, standards in order, then by name.
	rows.sort(key=lambda r: (order.get(r["standard"], 999), (r["student_name"] or "").upper(), r["kind"]))
	rows.sort(key=lambda r: r["month"], reverse=True)

	per_student = Counter(r["student"] for r in rows)
	for r in rows:
		r["meetings"] = per_student[r["student"]]

	def by_month(rows):
		"""Month key -> counts; None for a month still to come."""
		return {
			m["key"]: _counts([r for r in rows if r["month"] == m["key"]]) if m["start"] <= ctx.today else None
			for m in columns
		}

	std_rows = []
	for row in ctx.rows:
		mine = [r for r in rows if r["standard"] == row["key"]]
		std_rows.append({
			"key": row["key"],
			"label": row["label"].upper(),
			"values": by_month(mine),
			**_counts(mine),
		})

	return {
		**ctx.head("tl_meeting_not_done", "Parent Meeting Not Done"),
		"today": str(ctx.today),
		"period": f"{columns[0]['month']} {columns[0]['year']}" if ctx.filters.month and columns else "All months",
		"threshold": THRESHOLD,
		"columns": serialize_columns(columns),
		"standards": std_rows,
		"totals": {
			"values": by_month(rows),
			**_counts(rows),
			"students": len(per_student),
			"not_informed": sum(1 for r in rows if not r["informed"]),
			"missed": sum(1 for r in rows if r["missed"]),
		},
		"rows": rows,
	}


def _counts(rows):
	return {
		"total": len(rows),
		"mistakes": sum(1 for r in rows if r["kind"] == MISTAKES),
		"attendance": sum(1 for r in rows if r["kind"] == ATTENDANCE),
	}


def _student_conditions(ctx):
	values = {"standards": [s.name for s in ctx.standards], "genders": ctx.genders}
	conditions = ["s.status = 'Active'", "s.standard in %(standards)s", "s.gender in %(genders)s"]
	if ctx.filters.batch:
		values["batches"] = _as_list(ctx.filters.batch)
		conditions.append("s.current_batch in %(batches)s")
	return values, " and ".join(conditions)


def _mistake_meetings(values, conditions):
	records = frappe.db.sql(
		f"""
		select r.name as record, r.month_start, r.test_count, r.study_count, r.behaviour_count,
			r.mistake_count, r.status as record_status, r.call_done, r.parents_informed,
			r.parents_informed_on as informed_on, {STUDENT_FIELDS}
		from `tab{MISTAKE_DOCTYPE}` r
		join `tabStudent` s on s.name = r.student
		where r.month_start between %(start)s and %(end)s
			and r.meeting_required = 1
			and ifnull(r.meeting_done, 0) = 0
			and {conditions}
		""",
		values,
		as_dict=True,
	)
	out = []
	for r in records:
		counts = {c: cint(r.pop(f"{c}_count")) for c in CATEGORIES}
		out.append({
			**r,
			"kind": MISTAKES,
			# Worst first; the categories that reached the meeting count.
			"categories": [
				{"category": c, "count": n}
				for c, n in sorted(counts.items(), key=lambda kv: -kv[1])
				if n >= THRESHOLD
			],
			"count": max(counts.values()),
			"absent": None,
			"late": None,
			"call_done": bool(cint(r.call_done)),
		})
	return out


def _attendance_meetings(values, conditions):
	"""Student-months with 5+ Absent / Late days whose Attendance Parent Meeting
	is missing or not done. Counted as Attendance Calls counts them."""
	due = frappe.db.sql(
		f"""
		select date_format(a.attendance_date, '%%Y-%%m-01') as month_start,
			count(*) as count, sum(a.status = 'Absent') as absent, sum(a.status = 'Late') as late,
			{STUDENT_FIELDS}
		from `tabStudent Attendance` a
		join `tabStudent` s on s.name = a.student
		where a.docstatus < 2
			and a.status in ('Absent', 'Late')
			and a.attendance_date between %(start)s and %(end)s
			and {conditions}
		group by a.student, month_start
		having count(*) >= {THRESHOLD}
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
			fields=["name", "student", "month_start", "parents_informed", "parents_informed_on", "meeting_done"],
		)
	}

	out = []
	for d in due:
		m = meetings.get((d.student, str(getdate(d.month_start))))
		if m and cint(m.meeting_done):
			continue
		out.append({
			**d,
			"kind": ATTENDANCE,
			"record": m.name if m else None,
			"record_status": None,
			"categories": [],
			"count": cint(d.count),
			"absent": cint(d.absent),
			"late": cint(d.late),
			"call_done": None,
			"parents_informed": m.parents_informed if m else 0,
			"informed_on": m.parents_informed_on if m else None,
		})
	return out
