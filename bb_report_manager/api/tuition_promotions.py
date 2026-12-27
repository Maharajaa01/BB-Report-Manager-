"""TL: Promote & Demote Students, read on the tuition site.

Every submitted Student Batch Transition (Promotion / Demote) in the period:

	promoted   moved to a better batch (lower display order: II -> I)
	demoted    moved to a lower batch (III -> IV)

Drafts have not moved the student yet, so they are not counted (only their
number is reported). A transition counts under the standard the student was in
when it was made (the transition's student snapshot), falling back to their
standard now.

Filters: academic_year (required), month, standard, batch (the batch moved
from or to), gender -- the TL register is printed per gender, as the other TL
sheets are.
"""

import json
from collections import Counter

import frappe
from frappe.utils import cint, date_diff, getdate

from bb_report_manager.api.common import get_month_columns, serialize_columns
from bb_report_manager.api.tuition import _as_list
from bb_report_manager.api.tuition_targets import Context

PROMOTION = "Promotion"
DEMOTE = "Demote"


@frappe.whitelist()
def get_tl_promotions(filters=None):
	ctx = Context(filters)
	months = get_month_columns(ctx.year.start_date, ctx.year.end_date, ctx.filters.month)
	batch_order = {
		b.name: cint(b.display_order) for b in frappe.get_all("Tuition Batch", fields=["name", "display_order"])
	}
	moves, drafts = _transitions(ctx, months, batch_order) if months and ctx.standards else ([], 0)

	elapsed = lambda m: m["start"] <= ctx.today  # noqa: E731

	std_rows = []
	for row in ctx.rows:
		mine = [t for t in moves if t["standard"] == row["key"]]
		std_rows.append({
			"key": row["key"],
			"label": row["label"].upper(),
			"values": {m["key"]: _counts([t for t in mine if t["month"] == m["key"]]) if elapsed(m) else None for m in months},
			**_counts(mine),
			"students": len({t["student"] for t in mine}),
		})
	totals = {
		"values": {m["key"]: _counts([t for t in moves if t["month"] == m["key"]]) if elapsed(m) else None for m in months},
		**_counts(moves),
		"students": len({t["student"] for t in moves}),
	}

	pairs = Counter((t["previous_batch"], t["new_batch"], t["status"]) for t in moves)
	batch_moves = [
		{"from": f, "to": to, "status": s, "count": n}
		for (f, to, s), n in sorted(
			pairs.items(), key=lambda p: (p[0][2] != PROMOTION, -p[1], batch_order.get(p[0][0], 99), p[0][1])
		)
	]

	per_student = Counter(t["student"] for t in moves)
	for t in moves:
		t["moves"] = per_student[t["student"]]

	period = f"{months[0]['month']} {months[0]['year']}" if ctx.filters.month and months else "All months"
	return {
		**ctx.head("tl_promotions", "Promote & Demote Students"),
		"period": period,
		"today": str(ctx.today),
		"columns": serialize_columns(months),
		"standards": std_rows,
		"totals": totals,
		"batch_moves": batch_moves,
		"batches": sorted(batch_order, key=lambda b: (batch_order[b], b)),
		"rows": sorted(moves, key=lambda t: (t["effective_date"] or "", t["transition"]), reverse=True),
		"drafts": drafts,
	}


def _counts(moves):
	return {
		"promoted": sum(1 for t in moves if t["status"] == PROMOTION),
		"demoted": sum(1 for t in moves if t["status"] == DEMOTE),
	}


def _transitions(ctx, months, batch_order):
	"""Submitted transitions dated in the months, for the standards / genders / batches picked."""
	start, end = months[0]["start"], min(getdate(months[-1]["end"]), ctx.today)
	if start > end:
		return [], 0
	values = {"start": start, "end": end, "genders": ctx.genders}
	batch_cond = ""
	batches = _as_list(ctx.filters.batch) if ctx.filters.batch else []
	if batches:
		values["batches"] = batches
		batch_cond = "and (t.previous_batch in %(batches)s or t.new_batch in %(batches)s)"

	records = frappe.db.sql(
		f"""
		select t.name, t.docstatus, t.student, t.previous_batch, t.new_batch, t.status, t.effective_date,
			t.reason, t.monthly_fees, t.student_details_json, t.owner,
			s.student_name, s.standard as current_standard, s.gender, s.current_batch, s.status as student_status,
			s.preferred_mobile_number, s.father_mobile_number, s.mother_mobile_number,
			s.guardian_mobile_number, s.father_name
		from `tabStudent Batch Transition` t
		join `tabStudent` s on s.name = t.student
		where t.docstatus < 2
			and t.effective_date between %(start)s and %(end)s
			and s.gender in %(genders)s
			{batch_cond}
		""",
		values,
		as_dict=True,
	)

	standards = {s.name for s in ctx.standards}
	out, drafts = [], 0
	for r in records:
		std = _snapshot(r.student_details_json).get("standard") or r.current_standard
		if std not in standards:
			continue
		if r.docstatus == 0:
			drafts += 1
			continue
		prev_order, new_order = batch_order.get(r.previous_batch), batch_order.get(r.new_batch)
		status = r.status
		if status not in (PROMOTION, DEMOTE) and prev_order is not None and new_order is not None:
			status = DEMOTE if new_order > prev_order else PROMOTION
		date = getdate(r.effective_date)
		out.append({
			"transition": r.name,
			"student": r.student,
			"student_name": (r.student_name or r.student).strip(),
			"standard": std,
			"std_label": ctx.std_label.get(std, std),
			"gender": r.gender,
			"previous_batch": r.previous_batch or "",
			"new_batch": r.new_batch or "",
			"status": status or "",
			# how many batches the student moved by (II -> IV = 2)
			"steps": abs(new_order - prev_order) if prev_order is not None and new_order is not None else None,
			"effective_date": str(date),
			"month": date.strftime("%Y-%m"),
			"days_ago": date_diff(ctx.today, date),
			"reason": (r.reason or "").strip(),
			"monthly_fees": r.monthly_fees or None,
			"current_batch": r.current_batch or "",
			"student_status": r.student_status or "",
			"mobile": _phone(r),
			"father_name": r.father_name or "",
		})
	return out, drafts


def _snapshot(raw):
	if not raw:
		return {}
	if isinstance(raw, dict):
		return raw
	try:
		data = json.loads(raw)
	except (TypeError, ValueError):
		return {}
	return data if isinstance(data, dict) else {}


def _phone(s):
	"""The parent's number the student prefers to be called on (the field names who, not the number)."""
	return (
		{
			"Father": s.father_mobile_number,
			"Mother": s.mother_mobile_number,
			"Guardian": s.guardian_mobile_number,
		}.get(s.preferred_mobile_number)
		or s.father_mobile_number
		or s.mother_mobile_number
		or s.guardian_mobile_number
		or ""
	)
