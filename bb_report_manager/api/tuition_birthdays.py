"""Admin dashboard: Student Birthday List, read on the tuition site.

Lists active students by birthday. Filters are the dashboard's usual ones:
	month     birth month ("March"); none = the whole year
	standard, batch, gender
Academic year is ignored: birthdays belong to every current student.

Photos are private files on the tuition site, so the ERP dashboard cannot link
to them. get_student_photo sends a small JPEG thumbnail (base64) that
api.dashboard.get_student_photo serves to the browser.
"""

import base64
import datetime
import hashlib
import io

import frappe
from frappe import _
from frappe.utils import getdate, today

from bb_report_manager.api.common import MONTH_NAMES, check_access, parse_filters
from bb_report_manager.api.tuition import _as_list, _require_tuition_site

PHOTO_SIZE = 320  # px, longest side of the thumbnail
STATUSES = ("Active",)


@frappe.whitelist()
def get_admin_birthdays(filters=None):
	check_access()
	_require_tuition_site()
	filters = parse_filters(filters)
	now = getdate(today())

	students = [_birthday_row(s, now) for s in _get_students(filters)]

	# The month strip and the summary tiles count every month, whatever month is picked.
	by_month = [0] * 12
	for s in students:
		by_month[s["birth_month"] - 1] += 1
	summary = {
		"today": sum(1 for s in students if s["days_until"] == 0),
		"next_7": sum(1 for s in students if s["days_until"] < 7),
		"next_30": sum(1 for s in students if s["days_until"] < 30),
		"this_month": by_month[now.month - 1],
		"total": len(students),
		"with_photo": sum(1 for s in students if s["photo"]),
	}

	if filters.month:
		if filters.month not in MONTH_NAMES:
			frappe.throw(_("Unknown month: {0}").format(filters.month))
		month_no = MONTH_NAMES.index(filters.month) + 1
		students = [s for s in students if s["birth_month"] == month_no]

	# Calendar order starting from today: the next birthday comes first.
	students.sort(key=lambda s: (s["days_until"], (s["student_name"] or "").upper()))

	return {
		"report": "admin_birthdays",
		"title": "STUDENTS BIRTHDAY LIST",
		"today": now,
		"generated_on": now,
		"month": filters.month or None,
		"by_month": [{"month": MONTH_NAMES[i], "label": MONTH_NAMES[i][:3].upper(), "count": c} for i, c in enumerate(by_month)],
		"summary": summary,
		"students": students,
	}


def _get_students(filters):
	conditions = {"status": ("in", STATUSES), "date_of_birth": ("is", "set")}
	if filters.standard:
		conditions["standard"] = ("in", _as_list(filters.standard))
	if filters.batch:
		conditions["current_batch"] = ("in", _as_list(filters.batch))
	if filters.gender:
		conditions["gender"] = ("in", _as_list(filters.gender))
	return frappe.get_all(
		"Student",
		filters=conditions,
		fields=[
			"name", "student_name", "standard", "gender", "current_batch", "date_of_birth",
			"image", "father_name", "mother_name", "school_name", "blood_group",
			"preferred_mobile_number", "preferred_whatsapp_number",
			"father_mobile_number", "mother_mobile_number", "guardian_mobile_number",
		],
	)


def birthday_in(year, dob):
	"""The birthday in `year`; 29 Feb falls on 28 Feb in other years."""
	try:
		return dob.replace(year=year)
	except ValueError:
		return datetime.date(year, 2, 28)


def birthday_info(dob, now):
	"""(next birthday, days until it, days since the last one, age turning)."""
	this_year = birthday_in(now.year, dob)
	upcoming = this_year if this_year >= now else birthday_in(now.year + 1, dob)
	previous = this_year if this_year <= now else birthday_in(now.year - 1, dob)
	return upcoming, (upcoming - now).days, (now - previous).days, upcoming.year - dob.year


def _birthday_row(s, now):
	dob = getdate(s.date_of_birth)
	upcoming, days_until, days_since, turns = birthday_info(dob, now)
	mobile = {
		"Father": s.father_mobile_number,
		"Mother": s.mother_mobile_number,
		"Guardian": s.guardian_mobile_number,
	}.get(s.preferred_mobile_number) or s.father_mobile_number or s.mother_mobile_number or s.guardian_mobile_number
	return {
		"student": s.name,
		"student_name": s.student_name,
		"standard": s.standard,
		"gender": s.gender,
		"batch": s.current_batch,
		"school": s.school_name,
		"blood_group": s.blood_group,
		"father_name": s.father_name,
		"mother_name": s.mother_name,
		"mobile": mobile,
		"whatsapp": s.preferred_whatsapp_number or mobile,
		"date_of_birth": dob,
		"birth_month": dob.month,
		"birth_day": dob.day,
		"next_birthday": upcoming,
		"days_until": days_until,
		"days_since": days_since,
		"turns": turns,
		# A version token: the browser re-fetches the photo only when it changes.
		"photo": hashlib.md5(s.image.encode()).hexdigest()[:10] if s.image else None,
	}


@frappe.whitelist()
def get_student_photo(student):
	"""A JPEG thumbnail of the student's photo, base64 encoded (None if missing)."""
	check_access()
	_require_tuition_site()
	file_url = frappe.db.get_value("Student", student, "image")
	if not file_url:
		return None
	file_name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not file_name:
		return None
	try:
		content = frappe.get_doc("File", file_name).get_content()
	except Exception:
		frappe.log_error(title=f"BB Report: could not read photo of {student}")
		return None
	return base64.b64encode(_thumbnail(content)).decode()


def _thumbnail(content):
	from PIL import Image, ImageOps

	try:
		img = ImageOps.exif_transpose(Image.open(io.BytesIO(content)))
		img.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
		if img.mode != "RGB":
			img = img.convert("RGB")
		out = io.BytesIO()
		img.save(out, format="JPEG", quality=82, optimize=True)
		return out.getvalue()
	except Exception:
		return content
