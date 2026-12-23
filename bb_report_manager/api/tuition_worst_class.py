"""Admin: Worst Class Report -- which STD - Batch has the most student mistakes and parent complaints.

Read on the tuition site. One row per STD - Batch (every pair with a mistake, a complaint
or a student enrolled now), worst first:

	mistakes    the TL register's six mistake types (Discipline, Critical, Attendance (Leave),
	            Study, Test, Home Work), counted against the batch the student was in that day
	complaints  Parent Complaints received, against the complaint's batch (else the student's)
	ranking     complaints first (most complaints = worst); classes with equal complaints
	            are ranked by total mistakes

Period: the Month filter, else the academic year up to today. Standard / Batch / Gender filters apply.
Drawn by HrListView (the server describes tiles, chips, bars and the table).
"""

from collections import Counter

import frappe
from frappe.utils import getdate

from bb_report_manager.api import insights as ins
from bb_report_manager.api.common import get_month_columns
from bb_report_manager.api.tuition import _as_list, _year_label
from bb_report_manager.api.tuition_targets import CATEGORIES, NO_BATCH, Context, _std_batch_rows

TITLE = "WORST CLASS REPORT - STD & BATCH WISE"


def _period(ctx):
	months = get_month_columns(ctx.year.start_date, ctx.year.end_date, ctx.filters.month)
	if not months:
		frappe.throw(frappe._("{0} is not in this academic year").format(ctx.filters.month))
	start, end = months[0]["start"], min(months[-1]["end"], ctx.today)
	label = ctx.filters.month or "Academic year to date"
	return start, end, label


def _complaints(ctx, start, end):
	if not ctx.standards:
		return []
	values = {"standards": [s.name for s in ctx.standards], "genders": ctx.genders, "start": start, "end": end}
	batch = ""
	if ctx.filters.batch:
		values["batches"] = _as_list(ctx.filters.batch)
		batch = "and ifnull(c.batch, s.current_batch) in %(batches)s"
	return frappe.db.sql(
		f"""
		select c.name, c.student, ifnull(c.standard, s.standard) as standard,
			ifnull(nullif(c.batch, ''), s.current_batch) as batch, c.status, c.complaint_for
		from `tabParent Complaint` c
		join `tabStudent` s on s.name = c.student
		where c.docstatus < 2
			and date(ifnull(c.received_on, c.creation)) between %(start)s and %(end)s
			and ifnull(c.standard, s.standard) in %(standards)s
			and s.gender in %(genders)s
			{batch}
		""",
		values,
		as_dict=True,
	)


@frappe.whitelist()
def get_admin_worst_class(filters=None):
	ctx = Context(filters)
	start, end, period = _period(ctx)

	events = ctx.mistakes(start, end)
	people = ctx.people(events)
	complaints = _complaints(ctx, start, end)

	# One row per STD - Batch: pairs with mistakes or enrolled students (from the TL sheet), plus complaint pairs.
	row_defs = {r["key"]: r for r in _std_batch_rows(ctx, events, people)}  # sets e.row_batch on each event
	std_order = {s.name: i for i, s in enumerate(ctx.standards)}
	for c in complaints:
		key = f"{c.standard}|{c.batch or NO_BATCH}"
		if key not in row_defs:
			label = ctx.std_label.get(c.standard, c.standard)
			row_defs[key] = {"key": key, "label": f"{label} - {c.batch}" if c.batch else f"{label} - No batch", "strength": 0}

	cat_counts = Counter((f"{e.standard}|{e.row_batch}", e.category) for e in events)
	students_with = {}
	for e in events:
		students_with.setdefault(f"{e.standard}|{e.row_batch}", set()).add(e.student)
	comp_counts = Counter(f"{c.standard}|{c.batch or NO_BATCH}" for c in complaints)
	open_counts = Counter(f"{c.standard}|{c.batch or NO_BATCH}" for c in complaints if (c.status or "Open") != "Resolved")

	rows = []
	for key, r in row_defs.items():
		std, batch = key.split("|", 1)
		mistakes = sum(cat_counts[(key, c["key"])] for c in CATEGORIES)
		comp = comp_counts[key]
		if not mistakes and not comp and not r["strength"]:
			continue
		strength = r["strength"]
		rows.append({
			"class": r["label"],
			"std": ctx.std_label.get(std, std),
			"batch": batch if batch != NO_BATCH else "",
			"strength": strength,
			**{c["key"]: cat_counts[(key, c["key"])] for c in CATEGORIES},
			"mistakes": mistakes,
			"students_with": len(students_with.get(key, ())),
			"per_student": round(mistakes / strength, 1) if strength else None,
			"complaints": comp,
			"open_complaints": open_counts[key],
			"total": mistakes + comp,
			"_order": (std_order.get(std, 99), r["label"]),
		})
	rows.sort(key=lambda x: (-x["complaints"], -x["mistakes"], x["_order"]))
	for i, x in enumerate(rows, 1):
		x["rank"] = i
		x.pop("_order")

	worst = rows[0] if rows and (rows[0]["complaints"] or rows[0]["mistakes"]) else None
	most_comp = max(rows, key=lambda x: (x["complaints"], x["total"]), default=None)
	most_comp = most_comp if most_comp and most_comp["complaints"] else None
	rated = [x for x in rows if x["per_student"] is not None and x["strength"] >= 5]
	worst_rate = max(rated, key=lambda x: x["per_student"], default=None)
	total_mistakes = sum(x["mistakes"] for x in rows)
	stds = sorted({x["std"] for x in rows}, key=lambda s: next((i for i, st in enumerate(ctx.standards) if ctx.std_label[st.name] == s), 99))

	return {
		"report": "admin_worst_class",
		"title": TITLE,
		"subtitle": f"{period} · 6th to 12th STD - {ctx.gender_label}",
		"academic_year": ctx.year.name,
		"academic_year_label": _year_label(ctx.year),
		"generated_on": str(ctx.today),
		"tiles": [
			ins.tile("Worst class", worst["class"] if worst else "–",
				f"{worst['mistakes']} mistakes · {worst['complaints']} complaints" if worst else "no mistakes or complaints"),
			ins.tile("Most complaints", most_comp["class"] if most_comp else "–",
				f"{most_comp['complaints']} complaints ({most_comp['open_complaints']} open)" if most_comp else "no complaints"),
			ins.tile("Most mistakes per student", worst_rate["class"] if worst_rate and worst_rate["per_student"] else "–",
				f"{worst_rate['per_student']} per student ({worst_rate['strength']} students)" if worst_rate and worst_rate["per_student"] else "classes of 5+ students"),
			ins.tile("Total mistakes", total_mistakes, f"in {sum(1 for x in rows if x['mistakes'])} classes"),
			ins.tile("Parent complaints", len(complaints), f"{sum(x['open_complaints'] for x in rows)} still open"),
		],
		"group_key": "std",
		"group_label": "STD",
		"groups": [{"value": s, "count": sum(1 for x in rows if x["std"] == s)} for s in stds],
		"columns": [
			ins.col("class", "STD - Batch"),
			ins.col("complaints", "Complaints", num=True),
			ins.col("open_complaints", "Open Complaints", num=True),
			ins.col("strength", "Students", num=True),
			*[ins.col(c["key"], c["label"], num=True) for c in CATEGORIES],
			ins.col("mistakes", "Total Mistakes", num=True),
			ins.col("per_student", "Per Student", num=True),
		],
		"rows": rows,
		"link_key": None,
		"bars": [
			ins.bar_list("Most mistakes", {x["class"]: x["mistakes"] for x in rows}, limit=8),
			ins.bar_list("Most parent complaints", {x["class"]: x["complaints"] for x in rows}, limit=8),
			ins.bar_list("Mistakes by type", {c["label"]: sum(x[c["key"]] for x in rows) for c in CATEGORIES}),
			ins.bar_list("What parents complained about", Counter(c.complaint_for or "Not set" for c in complaints)),
		],
		"search_keys": ["class", "batch"],
		"footnote": (
			f"Period: {getdate(start).strftime('%d-%m-%Y')} to {getdate(end).strftime('%d-%m-%Y')}. Classes are ranked worst "
			"first by Parent Complaints; classes with the same number of complaints are ranked by Total Mistakes. Mistakes are the TL register's: Behaviour graded "
			"Discipline or Critical, Absent, Study Incomplete, Test Fail, Home Work Not Done; each counts against the batch "
			"the student was in that day. Complaints are Parent Complaints received in the period. Students = enrolled in "
			"the batch today. Per Student = Total Mistakes / Students."
		),
		"noun": "class",
	}
