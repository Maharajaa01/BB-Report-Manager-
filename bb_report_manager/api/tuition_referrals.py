"""Admin dashboard: Student Referral Report, read on the tuition site.

How referrals work on the tuition site (bb_tution_management):
	Student.referred_by          the student who referred this one
	Referral Coupon Code         one per referral (normally Rs 500), made when the
	                             referred student is saved; student_id = referrer,
	                             referred_for_student = the new student. Staff can
	                             also make one by hand, with any amount.
	Referral Coupon Code Detail  the coupon's row on the referrer's Student
	                             (coupon_code_details): used / used_date / valid_till
	Fee Invoice.coupon__code     comma separated coupons redeemed on that invoice

So per referrer this report gives: how many students they referred and who,
the amount earned (every coupon), used (redeemed on a fee invoice), still
available (unused, not expired) and expired -- with each coupon's invoice.

Filters: standard, batch, gender -- of the referrer. Academic year and month are
not used: a referrer's coupons span years. The page filters by referral month itself.
"""

import frappe
from frappe.utils import getdate, today

from bb_report_manager.api.common import check_access, parse_filters
from bb_report_manager.api.tuition import _as_list, _require_tuition_site

DETAIL = "Referral Coupon Code Detail"


@frappe.whitelist()
def get_admin_referrals(filters=None):
	check_access()
	_require_tuition_site()
	filters = parse_filters(filters)
	now = getdate(today())

	coupons = frappe.get_all(
		"Referral Coupon Code",
		fields=["name", "student_id", "amount", "valid_till", "creation", "referred_for_student", "referred_for_student_name"],
		order_by="creation asc",
	)
	referred = frappe.get_all(
		"Student",
		filters={"referred_by": ("is", "set")},
		fields=["name", "referred_by"],
	)

	referrer_ids = {c.student_id for c in coupons if c.student_id} | {s.referred_by for s in referred}
	referrers = _get_students(referrer_ids, filters)
	coupons = [c for c in coupons if c.student_id in referrers]
	referred = [s for s in referred if s.referred_by in referrers]

	details = _coupon_details([c.name for c in coupons])
	invoices = _redeeming_invoices([c.name for c in coupons])
	students = _get_students({c.referred_for_student for c in coupons if c.referred_for_student} | {s.name for s in referred})

	items = {sid: [] for sid in referrers}
	covered = set()  # (referrer, referred student) pairs that have a coupon
	for c in coupons:
		detail = details.get((c.name, c.student_id))
		invoice = invoices.get(c.name)
		kid = students.get(c.referred_for_student) if c.referred_for_student else None
		covered.add((c.student_id, c.referred_for_student))
		items[c.student_id].append(
			{
				"coupon": c.name,
				"amount": c.amount or 0,
				"status": _coupon_status(detail, invoice, now),
				"created_on": getdate(c.creation),
				"valid_till": c.valid_till,
				"used_date": (detail and detail.used_date) or (invoice and invoice.invoice_date) or None,
				"invoice": invoice and invoice.name,
				"invoice_date": invoice and invoice.invoice_date,
				"invoice_student": invoice and invoice.student,
				**_referred(kid, c.referred_for_student, c.referred_for_student_name, c.creation),
			}
		)

	# A referred student whose coupon was never made (or was deleted).
	for s in referred:
		if (s.referred_by, s.name) in covered:
			continue
		kid = students.get(s.name)
		items[s.referred_by].append(
			{
				"coupon": None,
				"amount": 0,
				"status": "no_coupon",
				"created_on": None,
				"valid_till": None,
				"used_date": None,
				"invoice": None,
				"invoice_date": None,
				"invoice_student": None,
				**_referred(kid, s.name, kid and kid.student_name, None),
			}
		)

	rows = []
	for sid, s in referrers.items():
		refs = sorted(items[sid], key=lambda r: (str(r["referred_on"] or ""), r["coupon"] or ""))
		if not refs:
			continue
		rows.append(
			{
				**_student(s),
				"father_name": s.father_name,
				"mobile": _mobile(s),
				"referrals": refs,
			}
		)
	rows.sort(key=lambda r: (-len(r["referrals"]), (r["student_name"] or "").upper()))

	return {
		"report": "admin_referrals",
		"title": "STUDENT REFERRAL REPORT",
		"today": now,
		"generated_on": now,
		"referrers": rows,
	}


def _coupon_status(detail, invoice, now):
	"""used / available / expired, or unlinked when the coupon is missing from
	the referrer's coupon table (it cannot be redeemed then)."""
	if (detail and detail.used) or invoice:
		return "used"
	if not detail:
		return "unlinked"
	if detail.valid_till and getdate(detail.valid_till) < now:
		return "expired"
	return "available"


def _referred(kid, student_id, name, created):
	"""The referred student's columns of a referral row."""
	return {
		"referred_student": student_id,
		"referred_name": (kid and kid.student_name) or name or student_id,
		"referred_standard": kid and kid.standard,
		"referred_batch": kid and kid.current_batch,
		"referred_status": kid and kid.status,
		"admission_date": kid and kid.admission_date,
		# When the referral happened: the new student's admission, else the coupon's date.
		"referred_on": (kid and kid.admission_date) or (created and getdate(created)) or None,
	}


def _student(s):
	return {
		"student": s.name,
		"student_name": s.student_name,
		"standard": s.standard,
		"batch": s.current_batch,
		"gender": s.gender,
		"status": s.status,
	}


def _get_students(names, filters=None):
	names = [n for n in names if n]
	if not names:
		return {}
	conditions = {"name": ("in", names)}
	if filters and filters.standard:
		conditions["standard"] = ("in", _as_list(filters.standard))
	if filters and filters.batch:
		conditions["current_batch"] = ("in", _as_list(filters.batch))
	if filters and filters.gender:
		conditions["gender"] = ("in", _as_list(filters.gender))
	rows = frappe.get_all(
		"Student",
		filters=conditions,
		fields=[
			"name", "student_name", "standard", "current_batch", "gender", "status", "admission_date",
			"father_name", "preferred_mobile_number",
			"father_mobile_number", "mother_mobile_number", "guardian_mobile_number",
		],
	)
	return {r.name: r for r in rows}


def _coupon_details(codes):
	"""The coupon's row on the referrer's Student, keyed by (coupon, referrer)."""
	if not codes:
		return {}
	rows = frappe.get_all(
		DETAIL,
		filters={"parenttype": "Student", "parentfield": "coupon_code_details", "referral_coupon_code": ("in", codes)},
		fields=["referral_coupon_code", "parent", "used", "used_date", "valid_till", "amount"],
	)
	return {(r.referral_coupon_code, r.parent): r for r in rows}


def _redeeming_invoices(codes):
	"""The submitted Fee Invoice each coupon was redeemed on, keyed by coupon."""
	if not codes:
		return {}
	rows = frappe.get_all(
		"Fee Invoice",
		filters={"docstatus": 1, "coupon__code": ("is", "set")},
		fields=["name", "student", "invoice_date", "coupon__code"],
		order_by="invoice_date asc",
	)
	wanted = set(codes)
	found = {}
	for r in rows:
		for code in (r.coupon__code or "").split(","):
			code = code.strip()
			if code in wanted and code not in found:
				found[code] = r
	return found


def _mobile(s):
	return (
		{
			"Father": s.father_mobile_number,
			"Mother": s.mother_mobile_number,
			"Guardian": s.guardian_mobile_number,
		}.get(s.preferred_mobile_number)
		or s.father_mobile_number
		or s.mother_mobile_number
		or s.guardian_mobile_number
	)
