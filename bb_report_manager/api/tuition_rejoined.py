"""Admin dashboard: Re-Join Students Report, read on the tuition site.

Every student who discontinued and later rejoined, taken from Student Rejoin Log
joined with Student (the same source StudentCount and Discontinued reports use).

A student who rejoined and then discontinued again is flagged with the new
discontinued date and reason from the Student record, so Admin sees both the
past discontinue -> rejoin spell and the current status in one place.

Filters: academic_year (required), month, standard, batch, gender.
Academic year and month filter on rejoined_date.
"""

from collections import Counter

import frappe
from frappe.utils import date_diff, getdate, today

from bb_report_manager.api.common import check_access, get_month_columns, parse_filters, serialize_columns
from bb_report_manager.api.tuition import GENDERS, _as_list, _get_academic_year, _require_tuition_site, _year_label


@frappe.whitelist()
def get_admin_rejoined(filters=None):
	check_access()
	_require_tuition_site()
	filters = parse_filters(filters)
	now = getdate(today())
	year = _get_academic_year(filters.academic_year)
	months = get_month_columns(year.start_date, year.end_date, filters.month)
	elapsed = [m for m in months if m["start"] <= now]

	standards = _standards(filters)
	genders = _as_list(filters.gender) if filters.gender else GENDERS
	batches = _as_list(filters.batch) if filters.batch else []

	logs = _rejoin_logs(months, standards, genders, batches) if months and standards else []
	history = _student_history({r.student for r in logs})

	rows = []
	for r in logs:
		meta = history.get(r.student, {})
		rejoin_num = meta.get("index_of", {}).get(r.name, 1)
		total_rejoins = meta.get("total", 1)
		is_latest = rejoin_num == total_rejoins

		rejoined_dt = getdate(r.rejoined_date) if r.rejoined_date else None
		disc_dt = getdate(r.discontinued_date) if r.discontinued_date else None
		gap_days = date_diff(rejoined_dt, disc_dt) if rejoined_dt and disc_dt else None
		days_since = date_diff(now, rejoined_dt) if rejoined_dt else None

		cur_disc_dt = getdate(r.cur_discontinued_date) if r.cur_discontinued_date else None
		discontinued_again = bool(
			is_latest
			and r.status == "Discontinued"
			and (not cur_disc_dt or not rejoined_dt or cur_disc_dt >= rejoined_dt)
		)

		if not is_latest:
			outcome = "Rejoined Again"
		elif discontinued_again:
			outcome = "Discontinued Again"
		elif r.status == "Suspended":
			outcome = "Suspended"
		elif r.status == "Active":
			outcome = "Active"
		else:
			outcome = r.status or "Unknown"

		reason_cat = (r.log_reason_category or "").strip() or "Not recorded"
		reason_text = (r.log_reason or "").strip()

		rows.append(
			{
				"rejoin_log": r.name,
				"student": r.student,
				"student_name": (r.student_name or r.student).strip(),
				"standard": r.standard or "",
				"group": r.subject_group or None,
				"gender": r.gender or "",
				"batch": r.current_batch or None,
				"admission_date": r.admission_date,
				"discontinued_date": r.discontinued_date,
				"rejoined_date": r.rejoined_date,
				"rejoin_month": rejoined_dt.strftime("%Y-%m") if rejoined_dt else "",
				"gap_days": gap_days,
				"days_since_rejoin": days_since,
				"discontinue_reason_category": reason_cat,
				"discontinued_reason": reason_text,
				"current_status": r.status or "",
				"outcome": outcome,
				"is_latest": is_latest,
				"rejoin_number": rejoin_num,
				"total_rejoins": total_rejoins,
				"discontinued_again": discontinued_again,
				"again_discontinued_date": r.cur_discontinued_date if discontinued_again else None,
				"again_discontinue_reason_category": (
					(r.cur_reason_category or "").strip() or None if discontinued_again else None
				),
				"again_discontinued_reason": (r.cur_reason or "").strip() if discontinued_again else "",
				"father_name": r.father_name or None,
				"mobile": _phone(r),
				"school": r.school_name or None,
				"area": r.area or None,
				"monthly_fee": r.monthly_fee,
				"scholarship": r.scholarship_student or 0,
			}
		)

	# Unique-student level summary so students who rejoined twice are not double-counted in retention.
	latest_by_student = {}
	for row in rows:
		prev = latest_by_student.get(row["student"])
		if not prev or row["rejoin_number"] > prev["rejoin_number"]:
			latest_by_student[row["student"]] = row

	unique_students = len(latest_by_student)
	still_active = sum(1 for row in latest_by_student.values() if row["current_status"] == "Active")
	disc_again_count = sum(1 for row in latest_by_student.values() if row["discontinued_again"])
	suspended_count = sum(1 for row in latest_by_student.values() if row["current_status"] == "Suspended")
	multi_rejoin_students = sum(1 for row in latest_by_student.values() if row["total_rejoins"] > 1)
	gaps = [row["gap_days"] for row in rows if row["gap_days"] is not None and row["gap_days"] >= 0]
	avg_gap = round(sum(gaps) / len(gaps), 1) if gaps else None
	max_gap = max(gaps) if gaps else None

	# Month-wise counts (for elapsed months in the selected range).
	by_month = []
	for m in elapsed:
		m_rows = [row for row in rows if row["rejoin_month"] == m["key"]]
		by_month.append(
			{
				"key": m["key"],
				"label": m["label"],
				"month": m["month"],
				"year": m["year"],
				"count": len(m_rows),
				"active": sum(1 for row in m_rows if row["current_status"] == "Active" and row["is_latest"]),
				"discontinued_again": sum(1 for row in m_rows if row["discontinued_again"]),
			}
		)

	# Standard-wise breakdown (only standards that have at least one rejoin).
	by_standard = []
	for s in standards:
		s_rows = [row for row in rows if row["standard"] == s.name]
		if not s_rows:
			continue
		s_latest = {}
		for row in s_rows:
			prev = s_latest.get(row["student"])
			if not prev or row["rejoin_number"] > prev["rejoin_number"]:
				s_latest[row["student"]] = row
		s_gaps = [row["gap_days"] for row in s_rows if row["gap_days"] is not None and row["gap_days"] >= 0]
		by_standard.append(
			{
				"standard": s.name,
				"rejoined": len(s_rows),
				"students": len(s_latest),
				"active": sum(1 for row in s_latest.values() if row["current_status"] == "Active"),
				"discontinued_again": sum(1 for row in s_latest.values() if row["discontinued_again"]),
				"avg_gap_days": round(sum(s_gaps) / len(s_gaps), 1) if s_gaps else None,
			}
		)

	# Reason-wise breakdown for the original discontinue before rejoining.
	reason_counts = Counter(row["discontinue_reason_category"] for row in rows)
	by_reason = [
		{"label": k, "count": n} for k, n in sorted(reason_counts.items(), key=lambda kv: (-kv[1], kv[0]))
	]

	period = (
		f"{months[0]['month']} {months[0]['year']}"
		if filters.month and months
		else (
			f"{elapsed[0]['month']} {elapsed[0]['year']} - {elapsed[-1]['month']} {elapsed[-1]['year']}"
			if elapsed
			else "All months"
		)
	)

	return {
		"report": "admin_rejoined",
		"title": "RE-JOIN STUDENTS REPORT",
		"academic_year": year.name,
		"academic_year_label": _year_label(year),
		"period": period,
		"generated_on": now,
		"today": now,
		"standards": [s.name for s in standards],
		"columns": serialize_columns(elapsed),
		"summary": {
			"total_rejoins": len(rows),
			"unique_students": unique_students,
			"still_active": still_active,
			"discontinued_again": disc_again_count,
			"suspended": suspended_count,
			"multi_rejoin_students": multi_rejoin_students,
			"retention_pct": round(100.0 * still_active / unique_students, 1) if unique_students else None,
			"avg_gap_days": avg_gap,
			"max_gap_days": max_gap,
		},
		"by_month": by_month,
		"by_standard": by_standard,
		"by_reason": by_reason,
		"rows": rows,
	}


def _standards(filters):
	conditions = {"is_active": 1}
	if filters.standard:
		conditions["name"] = ("in", _as_list(filters.standard))
	return frappe.get_all(
		"Standard",
		filters=conditions,
		fields=["name", "academic_order"],
		order_by="academic_order asc, `group` asc",
	)


def _rejoin_logs(months, standards, genders, batches):
	start, end = months[0]["start"], months[-1]["end"]
	conditions = [
		"l.rejoined_date between %(start)s and %(end)s",
		"s.standard in %(standards)s",
		"s.gender in %(genders)s",
	]
	values = {
		"start": start,
		"end": end,
		"standards": [s.name for s in standards],
		"genders": genders,
	}
	if batches:
		conditions.append("s.current_batch in %(batches)s")
		values["batches"] = batches

	return frappe.db.sql(
		f"""
		select l.name, l.student, l.rejoined_date, l.discontinued_date,
			l.discontinue_reason_category as log_reason_category,
			l.discontinued_reason as log_reason,
			l.creation,
			s.student_name, s.standard, s.`group` as subject_group, s.gender,
			s.current_batch, s.status, s.admission_date,
			s.discontinued__date as cur_discontinued_date,
			s.discontinue_reason_category as cur_reason_category,
			s.discontinued_reason as cur_reason,
			s.father_name, s.preferred_mobile_number,
			s.father_mobile_number, s.mother_mobile_number, s.guardian_mobile_number,
			s.school_name, s.area, s.monthly_fee, s.scholarship_student
		from `tabStudent Rejoin Log` l
		join `tabStudent` s on s.name = l.student
		where {" and ".join(conditions)}
		order by l.rejoined_date desc, l.creation desc
		""",
		values,
		as_dict=True,
	)


def _student_history(student_ids):
	"""All-time rejoin sequence per student, so each row knows its ordinal (1st, 2nd...) and total."""
	if not student_ids:
		return {}
	all_logs = frappe.get_all(
		"Student Rejoin Log",
		filters={"student": ("in", list(student_ids))},
		fields=["name", "student", "rejoined_date", "creation"],
		order_by="student asc, rejoined_date asc, creation asc",
	)
	grouped = {}
	for log in all_logs:
		grouped.setdefault(log.student, []).append(log.name)
	return {
		student: {"total": len(names), "index_of": {name: i for i, name in enumerate(names, 1)}}
		for student, names in grouped.items()
	}


def _phone(s):
	return (
		{
			"Father": s.father_mobile_number,
			"Mother": s.mother_mobile_number,
			"Guardian": s.guardian_mobile_number,
		}.get(s.preferred_mobile_number)
		or s.father_mobile_number
		or s.mother_mobile_number
		or s.guardian_mobile_number
		or None
	)
