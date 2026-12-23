"""Admin: Parent Occupation Report -- enrolled students segregated by their parents' occupation.

Read on the tuition site. Occupations are typed free-hand on the Student ("HOUSE WIFE", "Home maker",
"CARPENDER", "car driver"), so each is sorted into a group by the keyword rules below (first match wins).
The main group of a family is the father's occupation, else the guardian's when the father's is blank.

Students = enrolled now (admitted, not Discontinued / Suspended) in the year's standards, with the
Standard / Batch / Gender filters. Drawn by HrListView.
"""

import re
from collections import Counter

import frappe

from bb_report_manager.api import insights as ins
from bb_report_manager.api.tuition import _as_list, _year_label
from bb_report_manager.api.tuition_targets import Context

NOT_GIVEN = "Not given"
HOMEMAKER = "Homemaker"
OTHER = "Other"

# (group, pattern) in priority order; the pattern is matched against the upper-cased occupation.
RULES = [
	(NOT_GIVEN, r"^(NIL|NONE|NO|NA|N/A|[-_.\s]*)$"),
	("Late / Single parent", r"\bDIED\b|PASSED|LATE\b|SINGLE PARENT"),
	(HOMEMAKER, r"HOUSE\s*V?\s*WIFE|HOME\s*-?\s*MAKER|HOUSE\s*MAKER|^HOME$"),
	("Government job", r"GOVT|GOVERNMENT|POLICE|\bEB\b|\bMTC\b|TASMAC|ANGANWADI|RAILWAY|ARMY|POST OFFICE"),
	("Teaching / Education", r"TEACHER|PROFESSOR|LECTURER|TRAINER|TUTOR|SCHOOL|COACH"),
	("Business / Shop", r"BUSINESS|SHOP|STORE|DEALER|SELLER|VENDOR|STALL|CONTRACTOR|REAL[\s-]*ESTATE|SELF[\s-]*EMPLOY"
		r"|\bOWN\b|HOTEL|TRADER|AGENCY|INSTITUTE|GARMENTS|FURNITURE"),
	("Driver / Transport / Delivery", r"DRIV|\bAUTO\b|RIDER|DELIVERY|COURIER|CONDUCTOR|RAPIDO|TAXI|SWIGGY|ZOMATO|LORRY"),
	("Medical / Health", r"NURSE|MEDICAL|HOSPITAL|PH[IY]SIO|DENTAL|DOCTOR|PHARMA|CLINIC|LAB\b"),
	("Daily wages / Labour", r"DAILY|LABOUR|COOLI|WORKER|HOUSE\s*KEEP|SECURITY|WATCHMAN|WASHER|CARE\s*TAKER|PACK"
		r"|BUILDING|CIVIL WORK|^CIVIL$|FARMER|SERVER|HELPER|CLEAN|CANTEEN"),
	("Professional / IT / Engineer", r"ENGINEER|EGNEER|\bENG\b|\bI\.?T\b|SOFTWARE|CONSULTANT|ACCOUNT|MANAGER|HEAD\b"
		r"|DIRECTOR|FINANCE|BANK|TEAM LEAD|\bT\.L\b|APPRAISER|CAMS|HCL"),
	("Skilled trade", r"ELE[CT]?T?RIC|ELECTIC|PLUMB|C[AO]RPEN|PAINT|MECHANIC|WELD|MASON|TAILOR|TECHNICIAN|FABRICAT"
		r"|SMITH|BARB|BEAUTIC|MAKE\s*UP|PHOTOGRAPH|COOK|MASTER|MADTER|INTERIOR|CCTV|\bAC\b|FASHION|ARTIST|PRIEST|MAKER"),
	("Private job / Salaried", r"PRIVATE|SALAR|EMPLOYE|SUPERVISOR|OFFICE|EXECUTIVE|ADMIN|SALES|MARKET|CASHIER"
		r"|DATA ENTRY|RECEPTION|\bPVT\b|COMPANY|SERVICE|FIELD WORK|VERIFICATION|COLLECTION|L&T|CONSTRUCTION|ESTIMATION|ASST"
		r"|G\.R\.T|EYETEX"),
]
GROUPS = [g for g, _p in RULES if g != NOT_GIVEN] + [OTHER, NOT_GIVEN]
_COMPILED = [(g, re.compile(p)) for g, p in RULES]


def occupation_group(text):
	t = re.sub(r"\s+", " ", (text or "").upper()).strip()
	for group, pattern in _COMPILED:
		if pattern.search(t):
			return group
	return OTHER


def _tidy(text):
	t = re.sub(r"\s+", " ", (text or "")).strip()
	return "" if occupation_group(t) == NOT_GIVEN else t


def _students(ctx):
	if not ctx.standards:
		return []
	values = {"standards": [s.name for s in ctx.standards], "genders": ctx.genders}
	batch = ""
	if ctx.filters.batch:
		values["batches"] = _as_list(ctx.filters.batch)
		batch = "and s.current_batch in %(batches)s"
	return frappe.db.sql(
		f"""
		select s.name, s.student_name, s.standard, s.current_batch, s.gender,
			s.father_name, s.father_occupation, s.mother_name, s.mother_occupation,
			s.guardian_name, s.guardian_occupation, s.relation_with_guardian
		from `tabStudent` s
		where s.admission_date is not null
			and s.status not in ('Discontinued', 'Suspended')
			and s.standard in %(standards)s
			and s.gender in %(genders)s
			{batch}
		""",
		values,
		as_dict=True,
	)


@frappe.whitelist()
def get_admin_parent_occupation(filters=None):
	ctx = Context(filters)
	std_order = {s.name: i for i, s in enumerate(ctx.standards)}
	rows = []
	for s in sorted(_students(ctx), key=lambda s: (std_order.get(s.standard, 99), s.current_batch or "", (s.student_name or "").upper())):
		father, mother, guardian = _tidy(s.father_occupation), _tidy(s.mother_occupation), _tidy(s.guardian_occupation)
		f_group, m_group = occupation_group(father), occupation_group(mother)
		g_group = occupation_group(guardian)
		late = occupation_group(s.father_occupation) == "Late / Single parent"
		family = (
			f_group if father
			else g_group if guardian
			else "Late / Single parent" if late
			else NOT_GIVEN
		)
		std = ctx.std_label.get(s.standard, s.standard)
		rows.append({
			"student": s.name,
			"link": f"/app/student/{s.name}",
			"name": (s.student_name or s.name).strip(),
			"class": f"{std} - {s.current_batch}" if s.current_batch else std,
			"std": std,
			"gender": s.gender,
			"father": " · ".join(x for x in (s.father_name, father) if x),
			"father_occupation": father,
			"father_group": f_group if father else ("Late / Single parent" if late else NOT_GIVEN),
			"mother": " · ".join(x for x in (s.mother_name, mother) if x),
			"mother_occupation": mother,
			"mother_group": m_group if mother else NOT_GIVEN,
			"guardian": " · ".join(x for x in (s.guardian_name, s.relation_with_guardian, guardian) if x),
			"family_group": family,
		})

	family = Counter(r["family_group"] for r in rows)
	mothers = Counter(r["mother_group"] for r in rows)
	working_mothers = sum(n for g, n in mothers.items() if g not in (HOMEMAKER, NOT_GIVEN, "Late / Single parent"))
	known_mothers = sum(n for g, n in mothers.items() if g != NOT_GIVEN)
	top = [g for g, _n in family.most_common() if g not in (NOT_GIVEN, OTHER)][:2]
	groups = [g for g in GROUPS if family[g]] or GROUPS[:1]

	return {
		"report": "admin_parent_occupation",
		"title": "PARENT OCCUPATION REPORT",
		"subtitle": f"Students enrolled now · 6th to 12th STD - {ctx.gender_label}",
		"site": "tuition",
		"academic_year": ctx.year.name,
		"academic_year_label": _year_label(ctx.year),
		"generated_on": str(ctx.today),
		"tiles": [
			ins.tile("Students", len(rows), "enrolled now"),
			*[ins.tile(g, family[g], f"{round(100 * family[g] / len(rows))}% of families" if rows else "", open={"group": g})
				for g in top],
			ins.tile("Working mothers", working_mothers,
				f"{round(100 * working_mothers / known_mothers)}% of mothers with an occupation given" if known_mothers else "no mother occupation given"),
			ins.tile("Occupation not given", family[NOT_GIVEN], "father & guardian blank", open={"group": NOT_GIVEN} if family[NOT_GIVEN] else None),
		],
		"group_key": "family_group",
		"group_label": "Family occupation group",
		"groups": [{"value": g, "count": family[g]} for g in groups],
		"columns": [
			ins.col("name", "Student", kind="link"),
			ins.col("class", "STD - Batch"),
			ins.col("family_group", "Family Group"),
			ins.col("father", "Father · Occupation"),
			ins.col("mother", "Mother · Occupation"),
			ins.col("mother_group", "Mother Group"),
			ins.col("guardian", "Guardian"),
		],
		"rows": rows,
		"link_key": "link",
		"bars": [
			ins.bar_list("Families by occupation group (father / guardian)", {g: family[g] for g in GROUPS}),
			ins.bar_list("Mothers by occupation group", {g: mothers[g] for g in GROUPS}),
			ins.bar_list("Most common father occupations", Counter(r["father_occupation"].upper() for r in rows if r["father_occupation"]), limit=10),
			ins.bar_list("Not-given occupations by STD", Counter(r["std"] for r in rows if r["family_group"] == NOT_GIVEN)),
		],
		"search_keys": ["name", "class", "father", "mother", "guardian", "family_group"],
		"footnote": (
			"Students enrolled now (admitted, not Discontinued or Suspended). Occupations are typed free-hand on the "
			"Student record, so each is sorted into a group by keywords (e.g. 'House wife', 'Home maker' → Homemaker; "
			"'Car driver', 'Auto driver' → Driver; 'Carpender', 'Electrician' → Skilled trade). Family Group is the "
			"father's occupation, or the guardian's when the father's is blank. Fill the occupation on the Student to "
			"reduce 'Not given'."
		),
		"noun": "student",
	}
