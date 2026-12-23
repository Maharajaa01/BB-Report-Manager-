/** Shapes returned by bb_report_manager.api.dashboard (see api/tuition.py). */

export interface AcademicYear {
	name: string
	start_date: string
	end_date: string
	is_active: number
}

export interface FilterOptions {
	academic_years: AcademicYear[]
	default_academic_year: string | null
	standards: { name: string; group: string | null; academic_order: number }[]
	batches: { name: string }[]
	genders: string[]
	/** Base URL of the tuition site, for linking to Student records ("" when local). */
	tuition_site_url: string
}

export interface Filters {
	academic_year: string
	month: string
	standard: string
	batch: string
	gender: string
}

export interface MonthColumn {
	key: string // "2026-10"
	label: string // "OCT"
	month: string // "October"
	year: number
}

export interface GridRow {
	key: string // "10TH|Boys"
	label: string // "10TH STD - BOYS"
	standard: string
	gender: string
	idx: number
	values: Record<string, number | null>
	total: number
}

export interface MovementRow {
	key: string
	label: string // "October 2026"
	short: string // "OCT"
	opening: number
	joined: number
	rejoined: number
	discontinued: number
	closing: number
	net: number
	present: number
	boys: number
	girls: number
	running: boolean
}

export interface Summary {
	as_of: string
	strength: number
	strength_prev: number | null
	strength_prev_label: string | null
	boys: number
	girls: number
	opening: number
	joined: number
	rejoined: number
	discontinued: number
	enrolled: number
	retention: number | null
	period: string
}

export interface BatchBreakdown {
	month_key: string
	label: string
	batches: string[]
	rows: { standard: string; values: Record<string, number>; no_batch: number; boys: number; girls: number; total: number }[]
	totals: { values: Record<string, number>; no_batch: number; boys: number; girls: number; total: number }
}

export interface StudentCountReport {
	report: "student_count"
	title: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	columns: MonthColumn[]
	rows: GridRow[]
	totals: { values: Record<string, number | null>; total: number }
	summary: Summary | null
	movement: MovementRow[]
	batch_breakdown: BatchBreakdown | null
}

export type DetailKind = "present" | "opening" | "joined" | "rejoined" | "discontinued" | "closing"

/** What a clicked number stands for; sent to get_report_detail. */
export interface DetailQuery {
	kind: DetailKind | FeeKind
	row?: string | null
	month?: string | null
	batch?: string | null
}

export interface StudentDetail {
	student: string
	student_name: string
	standard: string
	gender: string
	batch: string | null
	status: string
	admission_date: string | null
	discontinued_date: string | null
	rejoined_date: string | null
	discontinue_reason: string | null
	father_name: string | null
	mobile: string | null
	school: string | null
	area: string | null
	monthly_fee: number | null
	scholarship: number
	events: string[]
}

// ------------------------------------------------------------------ admin dashboard

export type AdminMetric = "admin_enquiry" | "admin_total" | "admin_actual" | "admin_discontinued"
export type AdminSectionKey = "junior" | "senior_boys" | "senior_girls"
/** Count sheets also serve the TL "Discontinue Students" sheet, a single "tl" section. */
export type CountSectionKey = AdminSectionKey | "tl"
export type AdminKind = "enquiry" | "joined" | "total" | "actual" | "discontinued"

export interface EJ {
	e: number
	j: number
}

interface AdminRowBase {
	key: string // "11TH Commerce|Girls|Business Maths"
	label: string // "11TH COMMERCE (BM)"
	standard: string
	gender: string
	group: string
	idx: number
}

export interface AdminCountRow extends AdminRowBase {
	values: Record<string, number | null>
	highest: number | null
	highest_month: string | null
}

export interface AdminEnquiryRow extends AdminRowBase {
	values: Record<string, EJ | null>
	total: EJ
}

export interface AdminCountSection {
	key: CountSectionKey
	label: string
	rows: AdminCountRow[]
	totals: { values: Record<string, number | null>; highest: number | null; highest_month: string | null }
}

export interface AdminEnquirySection {
	key: AdminSectionKey
	label: string
	rows: AdminEnquiryRow[]
	totals: { values: Record<string, EJ | null>; total: EJ }
}

export interface EnquirySummary {
	enquiries: number
	joined: number
	conversion: number | null
	by_status: { label: string; count: number }[]
	by_source: { label: string; count: number }[]
	no_group: number
	period: string
}

interface AdminReportBase {
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	columns: MonthColumn[]
}

export interface AdminCountReport extends AdminReportBase {
	report: "admin_total" | "admin_actual" | "admin_discontinued"
	sections: AdminCountSection[]
	/** Standard x batch: the latest month for strength sheets, every month so far for discontinued. */
	batch_breakdown?: BatchBreakdown
	/** Discontinued only: why students left, most common first. */
	reasons?: { label: string; count: number }[]
}

export interface AdminEnquiryReport extends AdminReportBase {
	report: "admin_enquiry"
	sections: AdminEnquirySection[]
	summary: EnquirySummary
}

export type AdminReport = AdminCountReport | AdminEnquiryReport

export interface AdminDetailQuery {
	kind: AdminKind
	row?: string | null
	month?: string | null
	section?: CountSectionKey | null
	/** Narrow the drill-down to one standard and/or batch ("__none__" = no batch). */
	standard?: string | null
	batch?: string | null
	/** Shown in the dialog title. */
	label: string
}

export interface EnquiryDetail {
	enquiry: string
	applicant_name: string
	enquiry_date: string | null
	standard: string
	group: string | null
	gender: string
	status: string
	source: string | null
	father_name: string | null
	mobile: string | null
	school: string | null
	area: string | null
	remarks: string | null
	next_follow_up_date: string | null
}

export type DetailResult =
	| { type: "table"; site: "tuition" | "erp"; columns: TableColumn[]; rows: Record<string, unknown>[]; link_key?: string | null }
	| { type: "student"; rows: StudentDetail[] }
	| { type: "enquiry"; rows: EnquiryDetail[] }
	| { type: "fee"; rows: FeeDetail[] }

// ------------------------------------------------------------------ Manager Report 2: fees pending after the 15th

export interface FeeColumn extends MonthColumn {
	/** ok = judged; future = its 15th has not passed; no_data = before invoices began */
	state: "ok" | "future" | "no_data"
}

export interface FeeMonth {
	key: string
	label: string
	short: string
	due: number
	on_time: number
	pending: number
	pending_pct: number | null
	balance_on_cutoff: number
	paid_late: number
	still_pending: number
	still_pending_amount: number
}

export interface FeesPendingReport {
	report: "fees_pending"
	title: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	columns: FeeColumn[]
	rows: GridRow[]
	totals: { values: Record<string, number | null>; total: number }
	monthly: FeeMonth[]
	data_from: string | null
	yearly_students: number
	summary: {
		month: string
		pending: number
		pending_prev: number | null
		prev_label: string | null
		due: number
		pending_pct: number | null
		balance_on_cutoff: number
		still_pending: number
		still_pending_amount: number
		paid_late: number
	} | null
	batch_breakdown: BatchBreakdown | null
}

export type FeeKind = "pending" | "due" | "on_time" | "paid_late" | "still_pending"

export interface FeeDetail extends StudentDetail {
	fee_month: string
	fee_month_key: string
	fee: number | null
	paid_by_cutoff: number | null
	balance_on_cutoff: number | null
	paid_late_on: string | null
	still_pending: boolean
	pending_today: number | null
	on_time: boolean
}

// ------------------------------------------------------------------ Target Charts (Asst. Manager, TL)

export interface TargetPerson {
	id: string
	name: string
	/** "10th - II" for a student, "Designation - Department" for staff */
	detail: string
	count: number
}

export interface TargetCell {
	total: number
	/** Everyone with a mistake in the cell, most mistakes first; the first two are the "last 2 places". */
	people: TargetPerson[]
}

export interface TargetRow {
	key: string
	label: string
	idx: number
	future?: boolean
	cells: Record<string, TargetCell>
	/** STD - Batch sheet: the row's mistakes and how many students made them. */
	total?: number
	students?: number
}

export interface TargetTable {
	key: string
	label: string
	start?: string
	end?: string
	future?: boolean
	rows: TargetRow[]
	totals: Record<string, number>
	total?: number
	students?: number
}

export interface TargetInsights {
	month_key: string
	month_label: string
	/** "STD - Batch" or "Department" */
	group_head: string
	summary: {
		total: number
		prev_total: number | null
		prev_label: string | null
		people: number
		ten_plus: number
		by_category: { key: string; label: string; count: number; prev: number | null }[]
	}
	trend: { key: string; label: string; short: string; running: boolean; by_category: Record<string, number>; total: number }[]
	top: (TargetPerson & { by_category: Record<string, number> })[]
	groups: { label: string; by_category: Record<string, number>; total: number; people: number }[]
}

interface TargetBase {
	insights: TargetInsights
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	/** "November 2026" -- the month the sheet covers */
	period: string
}

export interface TargetGridReport extends TargetBase {
	report: "am_weekly" | "am_monthly" | "tl_weekly" | "tl_monthly" | "tl_std_batch" | "hr_weekly" | "hr_monthly"
	row_head: string
	/** Rows end with Total and Students columns. */
	row_totals?: boolean
	categories: { key: string; label: string }[]
	tables: TargetTable[]
}

export interface TenPlusReport extends TargetBase {
	report: "am_ten_plus" | "tl_ten_plus"
	sub_head: string
	lists: { key: string; label: string; people: TargetPerson[] }[]
}

export type TargetReport = TargetGridReport | TenPlusReport

// ------------------------------------------------------------------ Manager Charts 3 - 9 (generic shapes)

/** A drill-down the dashboard sends back: which records sit behind a number. */
export interface ManagerQuery {
	kind: string
	row?: string | null
	month?: string | null
	section?: string | null
	batch?: string | null
}

export interface TableColumn {
	key: string
	label: string
	num?: boolean
	/** how the cell prints: date / datetime / link / check */
	kind?: "date" | "datetime" | "link" | "check" | null
}

export interface TableBlock {
	title: string
	columns: TableColumn[]
	rows: Record<string, unknown>[]
	link_key?: string | null
	empty?: string
}

/** List sheets drawn by HrListView (HR recruitment & joining, Admin Worst Class): the server describes tiles, chips, bars and table. */
export interface HrTile extends Omit<InsightTile, "open"> {
	/** clicking the tile picks this chip */
	open: { group?: string } | null
}

export interface HrListReport {
	report: "hr_job_enquiry" | "hr_registration_fees" | "hr_staff_joined" | "hr_skills" | "admin_worst_class" | "admin_parent_occupation"
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	tiles: HrTile[]
	group_key: string | null
	group_label: string
	groups: { value: string; count: number }[]
	columns: TableColumn[]
	rows: Record<string, unknown>[]
	link_key: string | null
	/** "tuition": record links open on the tuition site */
	site?: "tuition" | "erp"
	bars: { title: string; rows: { label: string; count: number; key?: string }[]; limit: number }[]
	search_keys: string[]
	footnote: string
	noun: string
}

export interface InsightTile {
	label: string
	value: number | string | null
	fmt?: "points" | "pct" | null
	sub: string
	delta: number | null
	delta_label: string
	higher_is_good: boolean
	open: ManagerQuery | null
}

export interface ManagerInsights {
	tiles: InsightTile[]
	chart: {
		title: string
		series: [string, string]
		bars: { key: string; label: string; short: string; running: boolean; lower: number; upper: number }[]
		note: string
	}
	bars: { title: string; rows: { label: string; count: number; key: string | null }[]; limit?: number }[]
	tables: TableBlock[]
}

export interface SheetRow {
	key: string
	label: string
	idx: number
	values: Record<string, number | null>
	total: number
	/** Work list sheet: Daily / Weekly / Monthly behind each month's number. */
	split?: Record<string, Record<string, number>>
}

export interface ManagerGridReport {
	report: "parent_complaint" | "discontinued" | "kpi_points" | "staff_count" | "work_mistakes" | "hr_discontinued"
	title: string
	row_head?: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	columns: MonthColumn[]
	rows: SheetRow[]
	totals: { values: Record<string, number | null>; total: number }
	insights: ManagerInsights
}

export interface ProblemRow {
	date: string
	title: string
	who: string | null
	role: string | null
	kind: string | null
	status: string
	solved: boolean
	solved_at: string | null
	assigned: string | null
	source: string
	priority: string | null
	overdue: boolean
	link: string
}

export interface CriticalProblemsReport {
	report: "critical_problems"
	title: string
	academic_year_label: string
	generated_on: string
	columns: MonthColumn[]
	items: Record<string, ProblemRow[]>
	future: string[]
	insights: ManagerInsights
}

export interface SingleSheetReport {
	report: "single_sheet_problems"
	title: string
	academic_year_label: string
	generated_on: string
	period: string
	month_key: string
	rows: ProblemRow[]
	insights: ManagerInsights
}

// ---------------------------------------------------------------- birthdays (api/tuition_birthdays.py)

export interface BirthdayStudent {
	student: string
	student_name: string
	standard: string
	gender: string
	batch: string | null
	school: string | null
	blood_group: string | null
	father_name: string | null
	mother_name: string | null
	mobile: string | null
	whatsapp: string | null
	date_of_birth: string // "2012-03-14"
	birth_month: number // 1 - 12
	birth_day: number
	next_birthday: string
	/** 0 = today */
	days_until: number
	/** 0 = today; days since the most recent birthday */
	days_since: number
	/** Age on the next birthday. */
	turns: number
	/** Photo version token, null when the student has no photo. */
	photo: string | null
}

export interface BirthdayReport {
	report: "admin_birthdays"
	title: string
	today: string
	generated_on: string
	month: string | null
	by_month: { month: string; label: string; count: number }[]
	summary: { today: number; next_7: number; next_30: number; this_month: number; total: number; with_photo: number }
	students: BirthdayStudent[]
}

// ---------------------------------------------------------------- referrals (api/tuition_referrals.py)

/** used: redeemed on a fee invoice · available: unused, still valid · expired: unused, past valid till ·
 * unlinked: not in the referrer's coupon table, so it cannot be redeemed · no_coupon: referral without a coupon */
export type CouponStatus = "used" | "available" | "expired" | "unlinked" | "no_coupon"

export interface Referral {
	coupon: string | null
	amount: number
	status: CouponStatus
	created_on: string | null
	valid_till: string | null
	used_date: string | null
	invoice: string | null
	invoice_date: string | null
	/** Whose invoice the coupon was redeemed on (normally the referrer). */
	invoice_student: string | null
	/** null for a coupon made by hand without a referred student. */
	referred_student: string | null
	referred_name: string | null
	referred_standard: string | null
	referred_batch: string | null
	referred_status: string | null
	admission_date: string | null
	/** The referred student's admission date, else the coupon's date. */
	referred_on: string | null
}

export interface Referrer {
	student: string
	student_name: string
	standard: string
	batch: string | null
	gender: string
	status: string
	father_name: string | null
	mobile: string | null
	referrals: Referral[]
}

export interface ReferralReport {
	report: "admin_referrals"
	title: string
	today: string
	generated_on: string
	referrers: Referrer[]
}

// ---------------------------------------------------------------- Enquired - Not Joined

export interface NotJoinedRow {
	enquiry: string
	applicant_name: string | null
	enquiry_date: string | null
	standard: string
	group: string | null
	gender: string
	/** Open / Follow-up / Lost / Not set */
	status: string
	source: string | null
	father_name: string | null
	mobile: string | null
	school: string | null
	area: string | null
	remarks: string | null
	counselling: string | null
	parent_response: string | null
	/** The last call's follow-up date, else the enquiry's. */
	next_follow_up_date: string | null
	calls: number
	last_call_date: string | null
	last_call_note: string | null
	days_since: number | null
	/** An existing Student sharing a mobile number with the enquiry. */
	matched_student: string | null
	matched_student_name: string | null
	matched_standard: string | null
	/** The matched student has the same name: probably joined but never marked Converted. */
	matched_same_name: boolean
}

export interface NotJoinedReport {
	report: "admin_not_joined"
	title: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	today: string
	standards: string[]
	summary: { enquired: number; joined: number; not_joined: number; conversion: number | null }
	by_standard: { standard: string; enquired: number; joined: number }[]
	statuses: string[]
	rows: NotJoinedRow[]
}

// ------------------------------------------------------------------ TL: Promote & Demote

export type PromotionStatus = "Promotion" | "Demote"

export interface PromotionCounts {
	promoted: number
	demoted: number
}

/** One submitted Student Batch Transition. */
export interface PromotionRow {
	transition: string | number
	student: string
	student_name: string
	/** The standard the student was in when moved. */
	standard: string
	std_label: string
	gender: string
	previous_batch: string
	new_batch: string
	status: PromotionStatus | ""
	/** Batches moved by (II -> IV = 2), null when a batch has no order. */
	steps: number | null
	effective_date: string
	/** "2026-11" */
	month: string
	days_ago: number
	reason: string
	monthly_fees: number | null
	current_batch: string
	student_status: string
	mobile: string
	father_name: string
	/** The student's transitions in the period (1 = moved once). */
	moves: number
}

export interface PromotionStdRow extends PromotionCounts {
	key: string
	label: string
	/** Month key -> counts; null for a month still to come. */
	values: Record<string, PromotionCounts | null>
	students: number
}

export interface PromotionReport {
	report: "tl_promotions"
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	today: string
	period: string
	columns: MonthColumn[]
	standards: PromotionStdRow[]
	totals: PromotionCounts & { values: Record<string, PromotionCounts | null>; students: number }
	batch_moves: { from: string; to: string; status: PromotionStatus; count: number }[]
	/** Every batch, best first. */
	batches: string[]
	rows: PromotionRow[]
	/** Transitions saved as draft: they have not moved the student, so are not counted. */
	drafts: number
}

// ------------------------------------------------------------------ TL Call Works: Parent Meeting Not Done

/** What called the parents in: 5+ mistakes in a category, or 5+ Absent / Late days. */
export type MeetingKind = "mistakes" | "attendance"

export interface MeetingCounts {
	total: number
	mistakes: number
	attendance: number
}

/** One student-month whose parent meeting is due and not yet done. */
export interface MeetingRow {
	kind: MeetingKind
	student: string
	student_name: string
	standard: string
	std_label: string
	batch: string | null
	gender: string
	/** "2026-11" */
	month: string
	/** "Nov 2026" */
	month_label: string
	month_start: string
	/** The month is over: the meeting was missed, not just pending. */
	missed: boolean
	/** Worst category's mistakes, or the Absent + Late days. */
	count: number
	/** Mistakes: the categories at the meeting count, worst first. */
	categories: { category: "test" | "study" | "behaviour"; count: number }[]
	absent: number | null
	late: number | null
	/** Mistakes only: whether the level-1 call home was made. */
	call_done: boolean | null
	informed: boolean
	informed_on: string | null
	/** Days since the parents were informed (null if not informed). */
	days_waiting: number | null
	/** Student Mistake Record / Attendance Parent Meeting; null if none opened yet. */
	record: string | null
	record_status: string | null
	father_name: string | null
	mother_name: string | null
	mobile: string
	/** This student's meetings not done in the period. */
	meetings: number
}

export interface MeetingStdRow extends MeetingCounts {
	key: string
	label: string
	/** Month key -> counts; null for a month still to come. */
	values: Record<string, MeetingCounts | null>
}

export interface MeetingReport {
	report: "tl_meeting_not_done"
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	today: string
	period: string
	threshold: number
	columns: MonthColumn[]
	standards: MeetingStdRow[]
	totals: MeetingCounts & {
		values: Record<string, MeetingCounts | null>
		students: number
		not_informed: number
		missed: number
	}
	rows: MeetingRow[]
}

// ------------------------------------------------------------------ TL Call Works: 3+ / 5+ / 10+ Mistakes, Action Not Taken

/** Counted one by one, never added together. */
export type MistakeCategory = "test" | "study" | "behaviour" | "attendance"

/** Student Mistake Record side (Test / Study / Behaviour). */
export interface MistakeActions {
	record: string
	status: string
	call_done: boolean
	called_on: string | null
	informed: boolean
	informed_on: string | null
	meeting_done: boolean
	meeting_on: string | null
	photo: boolean
	/** Level 3 review row ticked, per category. */
	reviewed: Record<"test" | "study" | "behaviour", boolean>
}

/** Attendance Calls side (Absent + Late days). */
export interface AttendanceActions {
	/** Attendance Parent Meeting, null if none opened yet. */
	meeting: string | null
	/** Absent / Late days a call has covered. */
	called: number
	/** A call covers the priority (3 / 6 / 10) the count is in now. */
	call_done: boolean
	informed: boolean
	informed_on: string | null
	meeting_done: boolean
	photo: boolean
}

export interface MistakeActionRow {
	student: string
	student_name: string
	standard: string
	std_label: string
	batch: string | null
	gender: string
	month: string
	month_label: string
	month_start: string
	/** The month is over. */
	missed: boolean
	counts: Record<MistakeCategory, number>
	absent: number | null
	late: number | null
	mistakes: MistakeActions | null
	attendance: AttendanceActions | null
	father_name: string | null
	mother_name: string | null
	mobile: string
}

export interface MistakeActionReport {
	report: "tl_mistake_actions"
	title: string
	subtitle: string
	academic_year: string
	academic_year_label: string
	generated_on: string
	today: string
	period: string
	thresholds: number[]
	columns: MonthColumn[]
	standards: { key: string; label: string }[]
	rows: MistakeActionRow[]
}

// ---------------------------------------------------------------- admin: Re-Join Students

export type RejoinedOutcome = "Active" | "Discontinued Again" | "Suspended" | "Rejoined Again" | string

export interface RejoinedRow {
	rejoin_log: string
	student: string
	student_name: string
	standard: string
	group: string | null
	gender: string
	batch: string | null
	admission_date: string | null
	discontinued_date: string | null
	rejoined_date: string | null
	rejoin_month: string
	gap_days: number | null
	days_since_rejoin: number | null
	discontinue_reason_category: string
	discontinued_reason: string
	current_status: string
	outcome: RejoinedOutcome
	is_latest: boolean
	rejoin_number: number
	total_rejoins: number
	discontinued_again: boolean
	again_discontinued_date: string | null
	again_discontinue_reason_category: string | null
	again_discontinued_reason: string
	father_name: string | null
	mobile: string | null
	school: string | null
	area: string | null
	monthly_fee: number | null
	scholarship: number
}

export interface RejoinedMonth {
	key: string
	label: string
	month: string
	year: number
	count: number
	active: number
	discontinued_again: number
}

export interface RejoinedStandard {
	standard: string
	rejoined: number
	students: number
	active: number
	discontinued_again: number
	avg_gap_days: number | null
}

export interface RejoinedReport {
	report: "admin_rejoined"
	title: string
	academic_year: string
	academic_year_label: string
	period: string
	generated_on: string
	today: string
	standards: string[]
	columns: MonthColumn[]
	summary: {
		total_rejoins: number
		unique_students: number
		still_active: number
		discontinued_again: number
		suspended: number
		multi_rejoin_students: number
		retention_pct: number | null
		avg_gap_days: number | null
		max_gap_days: number | null
	}
	by_month: RejoinedMonth[]
	by_standard: RejoinedStandard[]
	by_reason: { label: string; count: number }[]
	rows: RejoinedRow[]
}
