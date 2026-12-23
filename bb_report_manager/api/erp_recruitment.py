"""HR recruitment and joining sheets, read on the ERP site (the bb_academy_hrms recruitment flow).

	hr_job_enquiry       Job Enquiry Report: every enquiry, with its selection result
	                     (Selected / Waiting List / Not Selected, or Pending while undecided)
	hr_registration_fees Job Registration Fees Report: the form fees collected (submitted registrations)
	hr_staff_joined      Staff Joined Report: employees whose joining date is in the period
	hr_skills            Skills Based Report: applicants' assessed skill, ratings, languages and extra skills

Every sheet has the same shape, drawn by HrListView.vue: tiles, chips to filter one field
(`group_key`), bar lists, and a table of rows. Period = the academic year (and Month filter).
"""

from collections import Counter

import frappe
from frappe.utils import flt

from bb_report_manager.api import insights as ins
from bb_report_manager.api.erp_manager import Sheet

SUBTITLE = "HR Target Chart"
PENDING = "Pending"
RESULTS = ("Selected", "Waiting List", "Not Selected", PENDING)
NOT_SET = "Not set"


def _period(sheet):
	"""First and last day the Month / academic year filters cover."""
	return sheet.months[0]["start"], sheet.months[-1]["end"]


def _response(sheet, report, title, *, tiles, columns, rows, group_key=None, group_label="", groups=(),
		bars=(), search_keys=(), footnote="", noun="record"):
	return {
		"report": report,
		"title": title,
		"subtitle": SUBTITLE,
		"academic_year": sheet.filters.academic_year,
		"academic_year_label": f"{sheet.start.year} - {sheet.end.year}",
		"generated_on": str(sheet.today),
		"tiles": tiles,
		"group_key": group_key,
		"group_label": group_label,
		# chips in a fixed order, with counts; empty groups stay so the filter is always the same
		"groups": [{"value": g, "count": sum(1 for r in rows if r.get(group_key) == g)} for g in groups],
		"columns": columns,
		"rows": rows,
		"link_key": "link",
		"bars": list(bars),
		"search_keys": list(search_keys),
		"footnote": footnote,
		"noun": noun,
	}


def _installed(doctype):
	return frappe.db.exists("DocType", doctype)


# ------------------------------------------------------------------ 8. Job Enquiry


@frappe.whitelist()
def get_hr_job_enquiry(filters=None):
	sheet = Sheet(filters)
	start, end = _period(sheet)
	rows = []
	if _installed("BB HR Job Enquiry"):
		enquiries = frappe.get_all(
			"BB HR Job Enquiry",
			filters={"enquiry_date": ["between", [start, end]]},
			fields=["name", "enquiry_date", "applicant_name", "phone_number", "email_id", "staff_type", "designation",
				"qualifications", "referral_source", "referral_platform", "referral_name", "status"],
			order_by="enquiry_date desc, creation desc",
		)
		applicants = {
			a.bbhr_job_enquiry: a
			for a in frappe.get_all(
				"Job Applicant",
				filters={"bbhr_job_enquiry": ["in", [e.name for e in enquiries] or [""]]},
				fields=["name", "bbhr_job_enquiry", "bbhr_selection", "bbhr_stage"],
			)
		}
		for e in enquiries:
			a = applicants.get(e.name)
			referral = " · ".join(x for x in (e.referral_source, e.referral_platform or e.referral_name) if x)
			rows.append({
				"enquiry": e.name,
				"link": f"/app/bb-hr-job-enquiry/{e.name}",
				"date": e.enquiry_date,
				"name": e.applicant_name,
				"mobile": e.phone_number,
				"email": e.email_id,
				"staff_type": e.staff_type,
				"designation": e.designation,
				"qualifications": e.qualifications,
				"referral": referral,
				"referral_source": e.referral_source or NOT_SET,
				"enquiry_status": e.status,
				"stage": a.bbhr_stage if a else ("Not registered" if e.status != "Registered" else ""),
				"result": (a.bbhr_selection if a and a.bbhr_selection else PENDING),
			})
	results = Counter(r["result"] for r in rows)
	registered = sum(1 for r in rows if r["enquiry_status"] == "Registered")
	return _response(
		sheet, "hr_job_enquiry", "JOB ENQUIRY REPORT",
		tiles=[
			ins.tile("Total enquiries", len(rows), "in the period"),
			ins.tile("Registered", registered, f"{round(100 * registered / len(rows)) if rows else 0}% paid the form fee"),
			*[ins.tile(r, results[r], "decision" if r != PENDING else "not decided yet", open={"group": r}) for r in RESULTS],
		],
		columns=[
			ins.col("name", "Candidate", kind="link"),
			ins.col("date", "Enquiry Date", kind="date"),
			ins.col("mobile", "Mobile"),
			ins.col("qualifications", "Qualification"),
			ins.col("staff_type", "Staff Type"),
			ins.col("referral", "Heard From"),
			ins.col("enquiry_status", "Enquiry"),
			ins.col("stage", "Stage"),
			ins.col("result", "Selection"),
		],
		rows=rows,
		group_key="result", group_label="Selection", groups=RESULTS,
		bars=[
			ins.bar_list("How they heard about us", Counter(r["referral_source"] for r in rows)),
			ins.bar_list("By stage", Counter(r["stage"] or NOT_SET for r in rows)),
		],
		search_keys=["name", "mobile", "email", "qualifications", "referral", "enquiry"],
		noun="enquiry",
		footnote="Enquiries dated in the period (BB HR Job Enquiry). Selection is the Job Applicant's Selection field "
			"(Office Use tab), set after the interview; Pending = not registered yet, or registered but not decided.",
	)


# ------------------------------------------------------------------ 9. Registration fees


@frappe.whitelist()
def get_hr_registration_fees(filters=None):
	sheet = Sheet(filters)
	start, end = _period(sheet)
	rows = []
	if _installed("BB HR Job Registration"):
		for r in frappe.get_all(
			"BB HR Job Registration",
			filters={"docstatus": 1, "registration_date": ["between", [start, end]]},
			fields=["name", "registration_date", "applicant_name", "phone_number", "amount", "payment_mode",
				"reference_no", "form_sent_on", "job_applicant"],
			order_by="registration_date desc, creation desc",
		):
			rows.append({
				"receipt": r.name,
				"link": f"/app/bb-hr-job-registration/{r.name}",
				"date": r.registration_date,
				"name": r.applicant_name,
				"mobile": r.phone_number,
				"amount": flt(r.amount),
				"payment_mode": r.payment_mode or NOT_SET,
				"reference_no": r.reference_no,
				"form_sent_on": r.form_sent_on,
				"month": sheet.month_of(r.registration_date)["month"] if sheet.month_of(r.registration_date) else "",
			})
	total = sum(r["amount"] for r in rows)
	modes = sorted({r["payment_mode"] for r in rows} | {"Cash", "UPI"}, key=lambda m: (m == NOT_SET, m))
	by_mode = Counter()
	for r in rows:
		by_mode[r["payment_mode"]] += r["amount"]
	by_month = Counter()
	for r in rows:
		by_month[r["month"]] += r["amount"]
	return _response(
		sheet, "hr_registration_fees", "JOB REGISTRATION FEES REPORT",
		tiles=[
			ins.tile("Fees collected", f"₹{total:,.0f}", "submitted registrations"),
			ins.tile("Registrations", len(rows), "receipts"),
			*[ins.tile(m, f"₹{by_mode[m]:,.0f}", f"{sum(1 for r in rows if r['payment_mode'] == m)} receipts", open={"group": m})
				for m in modes],
		],
		columns=[
			ins.col("receipt", "Receipt No", kind="link"),
			ins.col("date", "Date", kind="date"),
			ins.col("name", "Candidate"),
			ins.col("mobile", "Mobile"),
			ins.col("amount", "Amount (₹)", num=True),
			ins.col("payment_mode", "Mode"),
			ins.col("reference_no", "Reference"),
			ins.col("form_sent_on", "Form Emailed", kind="datetime"),
		],
		rows=rows,
		group_key="payment_mode", group_label="Mode", groups=modes,
		bars=[
			ins.bar_list("Amount by month (₹)", {k: round(v) for k, v in by_month.items() if k}),
			ins.bar_list("Amount by mode (₹)", {k: round(v) for k, v in by_mode.items()}),
		],
		search_keys=["name", "mobile", "receipt", "reference_no"],
		noun="receipt",
		footnote="Submitted Job Registrations (the form-fee bill) dated in the period. Cancelled receipts are left out.",
	)


# ------------------------------------------------------------------ 11. Staff joined


@frappe.whitelist()
def get_hr_staff_joined(filters=None):
	sheet = Sheet(filters)
	start, end = _period(sheet)
	rows = []
	for e in frappe.get_all(
		"Employee",
		filters={"date_of_joining": ["between", [start, end]]},
		fields=["name", "employee_name", "designation", "department", "date_of_joining", "relieving_date", "status",
			"employment_type", "cell_number", "gender"],
		order_by="date_of_joining desc, employee_name asc",
	):
		m = sheet.month_of(e.date_of_joining)
		rows.append({
			"employee": e.name,
			"link": f"/app/employee/{e.name}",
			"name": e.employee_name,
			"designation": e.designation,
			"department": e.department or NOT_SET,
			"joined": e.date_of_joining,
			"month": m["month"] if m else "",
			"employment_type": e.employment_type,
			"mobile": e.cell_number,
			"gender": e.gender,
			"status": e.status,
			"relieved": e.relieving_date,
		})
	statuses = ("Active", "Inactive", "Suspended", "Left")
	still = sum(1 for r in rows if r["status"] == "Active")
	return _response(
		sheet, "hr_staff_joined", "STAFF JOINED REPORT",
		tiles=[
			ins.tile("Staff joined", len(rows), "joining date in the period"),
			ins.tile("Still working", still, f"{round(100 * still / len(rows)) if rows else 0}% of joiners", open={"group": "Active"}),
			ins.tile("Left", sum(1 for r in rows if r["status"] == "Left"), "joined and already left", open={"group": "Left"}),
		],
		columns=[
			ins.col("name", "Staff", kind="link"),
			ins.col("employee", "Employee ID"),
			ins.col("joined", "Joined", kind="date"),
			ins.col("designation", "Designation"),
			ins.col("department", "Department"),
			ins.col("employment_type", "Type"),
			ins.col("mobile", "Mobile"),
			ins.col("status", "Status"),
			ins.col("relieved", "Relieved", kind="date"),
		],
		rows=rows,
		group_key="status", group_label="Status", groups=statuses,
		bars=[
			ins.bar_list("Joined by month", Counter(r["month"] for r in rows if r["month"])),
			ins.bar_list("By department", Counter(r["department"] for r in rows)),
			ins.bar_list("By designation", Counter(r["designation"] or NOT_SET for r in rows)),
		],
		search_keys=["name", "employee", "designation", "department", "mobile"],
		noun="staff",
		footnote="Employees whose Date of Joining is in the period, whatever their status today.",
	)


# ------------------------------------------------------------------ 12. Skills


def _split(text):
	"""'Tamil, English / Hindi' -> ['Tamil', 'English', 'Hindi'] (title case, no blanks)."""
	for sep in ("/", ";", "&", "\n"):
		text = (text or "").replace(sep, ",")
	return [w.strip().title() for w in text.split(",") if w.strip()]


@frappe.whitelist()
def get_hr_skills(filters=None):
	sheet = Sheet(filters)
	start, end = _period(sheet)
	fields = ["name", "applicant_name", "phone_number", "creation", "designation", "bbhr_stage", "bbhr_selection",
		"bbhr_skill_name", "bbhr_skill_rating", "bbhr_reading_skill", "bbhr_languages_known", "bbhr_additional_skills"]
	meta = frappe.get_meta("Job Applicant")
	fields = [f for f in fields if f in ("name", "applicant_name", "phone_number", "creation", "designation") or meta.has_field(f)]
	rows = []
	for a in frappe.get_all(
		"Job Applicant",
		filters={"creation": ["between", [f"{start} 00:00:00", f"{end} 23:59:59"]]},
		fields=fields,
		order_by="creation desc",
	):
		if not any(a.get(f) for f in ("bbhr_skill_name", "bbhr_skill_rating", "bbhr_reading_skill",
				"bbhr_languages_known", "bbhr_additional_skills")):
			continue
		rows.append({
			"applicant": a.name,
			"link": f"/app/job-applicant/{a.name}",
			"name": a.applicant_name,
			"mobile": a.phone_number,
			"applied": str(a.creation)[:10],
			"designation": a.designation,
			"skill": (a.get("bbhr_skill_name") or "").strip(),
			"skill_rating": a.get("bbhr_skill_rating") or "Not assessed",
			"reading": a.get("bbhr_reading_skill"),
			"languages": ", ".join(_split(a.get("bbhr_languages_known"))),
			"extra": (a.get("bbhr_additional_skills") or "").strip(),
			"stage": a.get("bbhr_stage"),
			"selection": a.get("bbhr_selection") or PENDING,
		})
	ratings = ("Perfect", "Ok", "Not Ok", "Not assessed")
	counts = Counter(r["skill_rating"] for r in rows)
	return _response(
		sheet, "hr_skills", "SKILLS BASED REPORT",
		tiles=[
			ins.tile("Applicants", len(rows), "with skills filled"),
			*[ins.tile(f"Skill: {r}", counts[r], "assessment rating" if r != "Not assessed" else "rating not given",
				open={"group": r}) for r in ratings],
		],
		columns=[
			ins.col("name", "Candidate", kind="link"),
			ins.col("applied", "Applied", kind="date"),
			ins.col("skill", "Skill"),
			ins.col("skill_rating", "Skill Rating"),
			ins.col("reading", "Reading Skill"),
			ins.col("languages", "Languages"),
			ins.col("extra", "Additional Course / Skills"),
			ins.col("stage", "Stage"),
			ins.col("selection", "Selection"),
		],
		rows=rows,
		group_key="skill_rating", group_label="Skill Rating", groups=ratings,
		bars=[
			ins.bar_list("By skill", Counter(r["skill"].title() for r in rows if r["skill"]), limit=10),
			ins.bar_list("Languages known", Counter(l for r in rows for l in r["languages"].split(", ") if l), limit=10),
			ins.bar_list("Reading skill", Counter(r["reading"] or "Not assessed" for r in rows)),
		],
		search_keys=["name", "mobile", "skill", "languages", "extra"],
		noun="applicant",
		footnote="Job Applicants created in the period with any skill filled in: Skill, Skill Rating and Reading Skill "
			"from the Office Use tab (interview assessment); Languages and Additional Course / Skills from the "
			"application form. Search to find candidates with a particular skill.",
	)
