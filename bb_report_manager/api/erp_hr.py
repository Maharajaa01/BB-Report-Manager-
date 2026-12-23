"""HR Target Chart -- all staff, read on the ERP site.

Built like the TL Target Chart, with departments in place of standards:

	hr_weekly        Staff - Last 2 Place (with Total Mistake) - Weekly Report, 4 weeks of the month
	hr_monthly       Staff - Last 2 Place (with Total Mistake) - Monthly Report
	hr_discontinued  Discontinue Staff: staff relieved, department x month

A mistake is an Employee Mistake that is Active and not withdrawn on review,
under the same five categories as the Asst. Manager chart (see erp_targets).
"""

from collections import Counter

import frappe
from frappe import _
from frappe.utils import getdate

from bb_report_manager.api import insights as ins
from bb_report_manager.api.common import get_month_columns
from bb_report_manager.api.erp_manager import EMPLOYEE_COLUMNS, Sheet, _employee_row, _employees
from bb_report_manager.api.erp_targets import CATEGORIES, TEN_PLUS_GROUPS, Context
from bb_report_manager.api.targets import Grid, build_insights, month_weeks, pick_month, serialize_period, week_of

NO_DEPT = "Not set"
SUBTITLE = "HR Target Chart"


def _dept(name):
	return name or NO_DEPT


def _dept_rows(events):
	"""Every department with an active employee or a mistake, A-Z ("Not set" last)."""
	names = {_dept(e.department) for e in events}
	names.update(_dept(d) for d in frappe.get_all("Employee", filters={"status": "Active"}, pluck="department"))
	return [{"key": d, "label": d} for d in sorted(names, key=lambda d: (d == NO_DEPT, d.upper()))]


def _load(ctx):
	month = pick_month(ctx.start, ctx.end, ctx.filters.month)
	year_events = ctx.mistakes(ctx.start, ctx.end)
	people = ctx.people(year_events)
	insights = build_insights(
		[(e.employee, e.column, getdate(e.date), e.department) for e in year_events],
		month,
		get_month_columns(ctx.start, ctx.end),
		CATEGORIES,
		people,
		TEN_PLUS_GROUPS,
		ctx.today,
	)
	insights["group_head"] = "Department"
	events = [e for e in year_events if month["start"] <= getdate(e.date) <= month["end"]]
	return month, events, people, insights


def _grid_response(ctx, report, title, period, tables, insights):
	return {
		**ctx.head(report, title),
		"subtitle": SUBTITLE,
		"period": period,
		"row_head": "Department",
		"categories": CATEGORIES,
		"tables": tables,
		"insights": insights,
	}


@frappe.whitelist()
def get_hr_weekly(filters=None):
	ctx = Context(filters)
	month, events, people, insights = _load(ctx)
	weeks = month_weeks(month)
	rows = _dept_rows(events)

	grids = {w["key"]: Grid(CATEGORIES) for w in weeks}
	for e in events:
		wk = week_of(weeks, e.date)
		if wk:
			grids[wk].add(_dept(e.department), e.column, e.employee)

	tables = [
		{**serialize_period(w), "future": w["start"] > ctx.today, **grids[w["key"]].build(rows, people)}
		for w in weeks
	]
	return _grid_response(
		ctx, "hr_weekly", "Staff - Last 2 Place (with Total Mistake) - Weekly Report",
		f"{month['month']} {month['year']}", tables, insights,
	)


@frappe.whitelist()
def get_hr_monthly(filters=None):
	ctx = Context(filters)
	month, events, people, insights = _load(ctx)
	grid = Grid(CATEGORIES)
	for e in events:
		grid.add(_dept(e.department), e.column, e.employee)
	label = f"{month['month']} {month['year']}"
	table = {**serialize_period(month), "key": month["key"], "label": label,
		"future": month["start"] > ctx.today, **grid.build(_dept_rows(events), people)}
	return _grid_response(
		ctx, "hr_monthly", "Staff - Last 2 Place (with Total Mistake) - Monthly Report", label, [table], insights,
	)


# ------------------------------------------------------------------ discontinued


def _relieved(sheet):
	"""Staff with a relieving date inside the sheet's months, each with its month key."""
	out = []
	for e in _employees():
		if e.relieving_date:
			m = sheet.month_of(e.relieving_date)
			if m and m["start"] <= sheet.today:
				e.month_key = m["key"]
				e.dept = _dept(e.department)
				out.append(e)
	return out


@frappe.whitelist()
def get_hr_discontinued(filters=None):
	sheet = Sheet(filters)
	left = _relieved(sheet)
	per = Counter((e.dept, e.month_key) for e in left)

	depts = {e.dept for e in left}
	depts.update(_dept(d) for d in frappe.get_all("Employee", filters={"status": "Active"}, pluck="department"))
	row_defs = [{"key": d, "label": d.upper()} for d in sorted(depts, key=lambda d: (d == NO_DEPT, d.upper()))]

	rows = []
	for idx, r in enumerate(row_defs, 1):
		values = {m["key"]: (None if m["start"] > sheet.today else per[(r["key"], m["key"])]) for m in sheet.months}
		rows.append({**r, "idx": idx, "values": values, "total": sum(v or 0 for v in values.values())})
	totals = ins.grid_totals(rows, sheet.months, sheet.today)

	per_month = Counter(e.month_key for e in left)
	cur, _prev = ins.latest_and_prev(sheet.months, sheet.today)
	cur_left = [e for e in left if cur and e.month_key == cur["key"]]
	keys = {r["label"]: r["key"] for r in row_defs}

	return {
		**sheet.head("staff_count", "DEPARTMENT"),
		"report": "hr_discontinued",
		"title": "DISCONTINUE STAFF - DEPARTMENT & MONTH WISE",
		"rows": rows,
		"totals": totals,
		"insights": {
			"tiles": [
				ins.delta_tile("Staff relieved", per_month, sheet.months, sheet.today, higher_is_good=False,
					sub="relieving date in the month", open_kind="left"),
				ins.tile("Relieved this year", len(left), "months so far",
					open={"kind": "left"} if left else None),
				ins.tile("Active staff", frappe.db.count("Employee", {"status": "Active"}), "today"),
			],
			"chart": ins.chart("Staff relieved per month", ["Relieved", ""], sheet.months, sheet.today, per_month,
				note="Click a month to see who was relieved."),
			"bars": [
				ins.bar_list("By department · this year", Counter(e.dept.upper() for e in left), keys),
				ins.bar_list(f"By designation · {ins.month_label(cur)}" if cur else "By designation",
					Counter(e.designation or "Not set" for e in cur_left)),
			],
			"tables": [],
		},
	}


@frappe.whitelist()
def get_hr_detail(report=None, filters=None, row_key=None, month_key=None, kind=None, batch=None, section=None):
	if kind != "left":
		frappe.throw(_("Unknown detail type {0}").format(kind))
	sheet = Sheet(filters)
	picked = sorted(
		(e for e in _relieved(sheet) if (not row_key or e.dept == row_key) and (not month_key or e.month_key == month_key)),
		key=lambda e: (str(e.relieving_date), (e.employee_name or "").upper()),
	)
	return {"type": "table", "site": "erp", "columns": EMPLOYEE_COLUMNS, "rows": [_employee_row(e) for e in picked],
		"link_key": "link"}
