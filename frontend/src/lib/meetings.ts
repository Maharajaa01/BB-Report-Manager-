/** TL Call Works -- Parent Meeting Not Done helpers: filtering, sorting and CSV rows (pure, so they are tested). */
import type { MeetingKind, MeetingReport, MeetingRow } from "@/api/types"
import type { Cell } from "@/lib/csv"
import { date } from "@/lib/format"

export type MeetingShow = "all" | "not_informed" | "informed" | "missed" | "pending" | "repeat"

export const SHOW: { key: MeetingShow; label: string; hint: string }[] = [
	{ key: "all", label: "All", hint: "" },
	{ key: "not_informed", label: "Parents not informed", hint: "Nobody has told the parents to come in yet" },
	{ key: "informed", label: "Informed, not come", hint: "Parents were told but have not met the staff" },
	{ key: "pending", label: "This month", hint: "Still time to hold the meeting" },
	{ key: "missed", label: "Missed (month over)", hint: "The month ended without the meeting" },
	{ key: "repeat", label: "2+ meetings due", hint: "Students owing more than one meeting in the period" },
]

export interface MeetingPick {
	kind: MeetingKind | ""
	show: MeetingShow
	/** Standard key from the STD x month table. */
	standard: string
	/** Month key ("2026-11"). */
	month: string
	search: string
}

export const NO_PICK: MeetingPick = { kind: "", show: "all", standard: "", month: "", search: "" }

export function matches(r: MeetingRow, p: MeetingPick): boolean {
	if (p.kind && r.kind !== p.kind) return false
	if (p.standard && r.standard !== p.standard) return false
	if (p.month && r.month !== p.month) return false
	if (p.show === "not_informed" && r.informed) return false
	if (p.show === "informed" && !r.informed) return false
	if (p.show === "missed" && !r.missed) return false
	if (p.show === "pending" && r.missed) return false
	if (p.show === "repeat" && r.meetings < 2) return false
	const q = p.search.trim().toLowerCase()
	if (!q) return true
	return [r.student_name, r.student, r.std_label, r.batch, r.father_name, r.mother_name, r.mobile, r.record]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export type MeetingSort = "month_desc" | "month_asc" | "count" | "standard" | "name"

export const SORTS: { key: MeetingSort; label: string }[] = [
	{ key: "month_desc", label: "Newest month" },
	{ key: "month_asc", label: "Oldest month" },
	{ key: "count", label: "Highest count" },
	{ key: "standard", label: "Standard" },
	{ key: "name", label: "Name" },
]

export function sortRows(rows: MeetingRow[], sort: MeetingSort, standardOrder: string[] = []): MeetingRow[] {
	const name = (r: MeetingRow) => (r.student_name || "").toUpperCase()
	const byName = (a: MeetingRow, b: MeetingRow) => name(a).localeCompare(name(b)) || a.kind.localeCompare(b.kind)
	const std = (r: MeetingRow) => {
		const i = standardOrder.indexOf(r.standard)
		return i === -1 ? 999 : i
	}
	const byStd = (a: MeetingRow, b: MeetingRow) => std(a) - std(b) || byName(a, b)
	const cmp: Record<MeetingSort, (a: MeetingRow, b: MeetingRow) => number> = {
		month_desc: (a, b) => b.month.localeCompare(a.month) || byStd(a, b),
		month_asc: (a, b) => a.month.localeCompare(b.month) || byStd(a, b),
		count: (a, b) => b.count - a.count || b.month.localeCompare(a.month) || byStd(a, b),
		standard: (a, b) => byStd(a, b) || b.month.localeCompare(a.month),
		name: (a, b) => byName(a, b) || b.month.localeCompare(a.month),
	}
	return [...rows].sort(cmp[sort])
}

export const KIND_LABEL: Record<MeetingKind, string> = { mistakes: "Mistakes", attendance: "Absent / Late" }

const CATEGORY_LABEL = { test: "Test", study: "Study", behaviour: "Behaviour" } as const

/** Why the parents were called in: "Test 6, Study 5" or "4 Absent + 2 Late". */
export function reason(r: MeetingRow): string {
	if (r.kind === "attendance") {
		const parts = [r.absent ? `${r.absent} Absent` : "", r.late ? `${r.late} Late` : ""].filter(Boolean)
		return parts.join(" + ") || `${r.count} days`
	}
	return r.categories.map((c) => `${CATEGORY_LABEL[c.category]} ${c.count}`).join(", ") || `${r.count} mistakes`
}

/** Where the meeting stands: the next step owed. */
export function stage(r: MeetingRow): string {
	if (!r.informed) return "Inform parents"
	return r.missed ? "Parents did not come" : "Awaiting meeting"
}

export function meetingsCsv(d: MeetingReport, rows: MeetingRow[]): Cell[][] {
	const months = d.columns.filter((m) => d.totals.values[m.key] !== null)
	return [
		["STD WISE & MONTH WISE (meetings not done)"],
		["STD", ...months.map((m) => m.label), "Mistakes", "Absent / Late", "Total"],
		...[...d.standards, { ...d.totals, key: "", label: "TOTAL" }].map((r): Cell[] => [
			r.label,
			...months.map((m) => r.values[m.key]?.total ?? ""),
			r.mistakes,
			r.attendance,
			r.total,
		]),
		[],
		["STUDENTS"],
		[
			"S.No", "Month", "Student ID", "Student Name", "STD", "Batch", "Gender", "Reason Type", "Reason", "Count",
			"Parents Informed", "Informed On", "Stage", "Call Home Done", "Record", "Father", "Mother", "Mobile",
		],
		...rows.map((r, i): Cell[] => [
			i + 1, r.month_label, r.student, r.student_name, r.std_label, r.batch, r.gender, KIND_LABEL[r.kind], reason(r),
			r.count, r.informed ? "Yes" : "No", date(r.informed_on), stage(r),
			r.call_done === null ? "" : r.call_done ? "Yes" : "No", r.record, r.father_name, r.mother_name, r.mobile,
		]),
	]
}
