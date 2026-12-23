"""Single entry point for the /bb-reports dashboard.

The browser only ever calls these methods on the site it is logged in to
(the ERP site). Each report says where its data lives:

	tuition -- bbacademy.dreamtechsolution.com, reached over its REST API with
	           the key/secret in BB Report Settings (or called in-process when
	           the dashboard runs on the tuition site itself)
	erp     -- this site
"""

import base64
import json

import frappe
import requests
from frappe import _

from bb_report_manager.api.common import check_access, parse_filters

TUITION = "tuition"
ERP = "erp"

REPORTS = {
	"student_count": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition.get_student_count",
		"detail": "bb_report_manager.api.tuition.get_student_count_detail",
	},
	"fees_pending": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_fees.get_fees_pending",
		"detail": "bb_report_manager.api.tuition_fees.get_fees_pending_detail",
	},
	# Admin dashboard ("Admin Wiro" registers)
	**{
		key: {
			"source": TUITION,
			"method": f"bb_report_manager.api.tuition_admin.get_{key}",
			"detail": "bb_report_manager.api.tuition_admin.get_admin_detail",
		}
		for key in ("admin_enquiry", "admin_total", "admin_actual", "admin_discontinued")
	},
	# Separate Total Enquiry / Total Joiners sheets: the same data as the combined
	# Enquiry & Joiners register, each showing one figure.
	**{
		key: {
			"source": TUITION,
			"method": "bb_report_manager.api.tuition_admin.get_admin_enquiry",
			"detail": "bb_report_manager.api.tuition_admin.get_admin_detail",
		}
		for key in ("admin_enquiries", "admin_joiners")
	},
	"admin_birthdays": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_birthdays.get_admin_birthdays",
	},
	"admin_not_joined": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_not_joined.get_admin_not_joined",
	},
	"admin_referrals": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_referrals.get_admin_referrals",
	},
	"admin_parent_occupation": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_occupations.get_admin_parent_occupation",
	},
	"admin_worst_class": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_worst_class.get_admin_worst_class",
	},
	"admin_rejoined": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_rejoined.get_admin_rejoined",
	},
	# Asst. Manager Target Chart: posting staff mistakes (this site)
	**{
		key: {"source": ERP, "method": f"bb_report_manager.api.erp_targets.get_{key}"}
		for key in ("am_weekly", "am_monthly", "am_ten_plus")
	},
	# HR Target Chart: all staff (this site)
	**{
		key: {"source": ERP, "method": f"bb_report_manager.api.erp_hr.get_{key}"}
		for key in ("hr_weekly", "hr_monthly")
	},
	"hr_discontinued": {
		"source": ERP,
		"method": "bb_report_manager.api.erp_hr.get_hr_discontinued",
		"detail": "bb_report_manager.api.erp_hr.get_hr_detail",
	},
	# HR recruitment & joining sheets (this site, bb_academy_hrms data)
	**{
		key: {"source": ERP, "method": f"bb_report_manager.api.erp_recruitment.get_{key}"}
		for key in ("hr_job_enquiry", "hr_registration_fees", "hr_staff_joined", "hr_skills")
	},
	# TL Target Chart: 6th - 12th STD student mistakes
	**{
		key: {"source": TUITION, "method": f"bb_report_manager.api.tuition_targets.get_{key}"}
		for key in ("tl_weekly", "tl_monthly", "tl_std_batch", "tl_ten_plus")
	},
	# Manager Charts 3 - 9 ("Manager wiro" register)
	**{
		key: {
			"source": TUITION,
			"method": f"bb_report_manager.api.tuition_manager.get_{key}",
			"detail": "bb_report_manager.api.tuition_manager.get_manager_detail",
		}
		for key in ("parent_complaint", "discontinued")
	},
	**{
		key: {
			"source": ERP,
			"method": f"bb_report_manager.api.erp_manager.get_{key}",
			"detail": "bb_report_manager.api.erp_manager.get_manager_detail",
			# one detail endpoint serves several sheets: it needs to know which
			"pass_report": True,
		}
		for key in ("kpi_points", "staff_count", "work_mistakes", "critical_problems", "single_sheet_problems")
	},
	"tl_discontinued": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_targets.get_tl_discontinued",
		"detail": "bb_report_manager.api.tuition_targets.get_tl_discontinued_detail",
	},
	"tl_promotions": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_promotions.get_tl_promotions",
	},
	# TL Call Works
	"tl_meeting_not_done": {
		"source": TUITION,
		"method": "bb_report_manager.api.tuition_tl_calls.get_tl_meeting_not_done",
	},
	# 3+ / 5+ / 10+ Mistakes and Action Not Taken: one dataset, the sheet picks the band.
	**{
		key: {"source": TUITION, "method": "bb_report_manager.api.tuition_tl_mistakes.get_tl_mistake_actions"}
		for key in ("tl_mistakes_3", "tl_mistakes_5", "tl_mistakes_10", "tl_action_not_taken")
	},
}


@frappe.whitelist()
def get_filter_options():
	check_access()
	options = _call(TUITION, "bb_report_manager.api.tuition.get_filter_options", {})
	# Lets the dashboard link a student number to its record on the tuition site.
	options["tuition_site_url"] = (
		"" if _is_local(TUITION) else (frappe.db.get_single_value("BB Report Settings", "tuition_site_url") or "").rstrip("/")
	)
	return options


@frappe.whitelist()
def get_report(report, filters=None):
	check_access()
	spec = _get_spec(report)
	return _call(spec["source"], spec["method"], {"filters": _dump(filters)})


@frappe.whitelist()
def get_report_detail(report, filters=None, row_key=None, month_key=None, kind=None, batch=None, section=None):
	check_access()
	spec = _get_spec(report)
	if not spec.get("detail"):
		frappe.throw(_("This report has no drill-down"))
	return _call(
		spec["source"],
		spec["detail"],
		{
			"filters": _dump(filters),
			"row_key": row_key,
			"month_key": month_key,
			"kind": kind or "present",
			"batch": batch,
			"section": section,
			"report": report if spec.get("pass_report") else None,
		},
	)


PHOTO_CACHE_SECONDS = 7 * 24 * 3600


@frappe.whitelist()
def get_student_photo(student, v=None):
	"""Serves a student's photo thumbnail from the tuition site, where photos are private.

	`v` is the version token from the birthday report: a changed photo gets a new
	cache key, so a cached thumbnail is never stale.
	"""
	check_access()
	cache_key = f"bb_report_photo|{student}|{v or ''}"
	data = frappe.cache.get_value(cache_key)
	if data is None:
		data = _call(TUITION, "bb_report_manager.api.tuition_birthdays.get_student_photo", {"student": student}) or ""
		frappe.cache.set_value(cache_key, data, expires_in_sec=PHOTO_CACHE_SECONDS)
	if not data:
		raise frappe.DoesNotExistError(_("No photo"))

	frappe.local.response.update(
		{
			"type": "download",
			"filename": f"{student}.jpg",
			"filecontent": base64.b64decode(data),
			"content_type": "image/jpeg",
			"display_content_as": "inline",
		}
	)


def _get_spec(report):
	spec = REPORTS.get(report)
	if not spec:
		frappe.throw(_("Unknown report: {0}").format(report))
	return spec


def _dump(filters):
	return json.dumps(parse_filters(filters), default=str)


def _call(source, method, params):
	# Unset arguments are left out, so each endpoint only receives what it accepts.
	params = {k: v for k, v in params.items() if v is not None}
	if source == ERP or _is_local(source):
		return frappe.get_attr(method)(**params)
	return _call_tuition(method, params)


def _is_local(source):
	"""The dashboard can also be opened on the tuition site itself."""
	return source == TUITION and bool(frappe.db.exists("DocType", "Student"))


def _call_tuition(method, params):
	settings = frappe.get_cached_doc("BB Report Settings")
	base_url = (settings.tuition_site_url or "").rstrip("/")
	api_secret = settings.get_password("api_secret", raise_exception=False)
	if not (base_url and settings.api_key and api_secret):
		frappe.throw(
			_("Tuition site connection is not configured. Set it in {0}.").format(
				'<a href="/app/bb-report-settings">BB Report Settings</a>'
			)
		)

	try:
		response = requests.post(
			f"{base_url}/api/method/{method}",
			data={k: v for k, v in params.items() if v is not None},
			headers={
				"Authorization": f"token {settings.api_key}:{api_secret}",
				"Accept": "application/json",
			},
			timeout=settings.timeout or 30,
		)
	except requests.RequestException as e:
		frappe.log_error(title="BB Report: tuition site unreachable")
		frappe.throw(_("Could not reach the tuition site: {0}").format(e))

	try:
		payload = response.json()
	except ValueError:
		payload = {}

	if response.status_code != 200:
		frappe.throw(
			_("Tuition site returned an error ({0}): {1}").format(
				response.status_code, _remote_message(payload) or response.reason
			)
		)
	return payload.get("message")


def _remote_message(payload):
	try:
		messages = json.loads(payload.get("_server_messages") or "[]")
		return " ".join(json.loads(m).get("message", "") for m in messages)
	except Exception:
		return payload.get("exception") or payload.get("exc_type")
