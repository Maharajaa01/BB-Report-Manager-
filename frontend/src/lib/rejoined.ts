/** Admin Re-Join Students helpers: filtering, sorting, formatting and CSV export (pure, so they are tested). */
import type { RejoinedReport, RejoinedRow } from "@/api/types"
import type { Cell } from "@/lib/csv"
import { date } from "@/lib/format"

export type OutcomeFilter = "" | "active" | "discontinued_again" | "suspended" | "multi"

export interface RejoinedPick {
	outcome: OutcomeFilter
	standard: string
	month: string
	reason: string
	search: string
}

export const NO_PICK: RejoinedPick = {
	outcome: "",
	standard: "",
	month: "",
	reason: "",
	search: "",
}

export function matches(r: RejoinedRow, pick: RejoinedPick): boolean {
	if (pick.outcome === "active" && !(r.current_status === "Active" && r.is_latest)) return false
	if (pick.outcome === "discontinued_again" && !r.discontinued_again) return false
	if (pick.outcome === "suspended" && !(r.current_status === "Suspended" && r.is_latest)) return false
	if (pick.outcome === "multi" && r.total_rejoins <= 1) return false
	if (pick.standard && r.standard !== pick.standard) return false
	if (pick.month && r.rejoin_month !== pick.month) return false
	if (pick.reason && r.discontinue_reason_category !== pick.reason) return false

	const q = pick.search.trim().toLowerCase()
	if (!q) return true
	return [
		r.student_name,
		r.student,
		r.rejoin_log,
		r.standard,
		r.group,
		r.batch,
		r.father_name,
		r.mobile,
		r.school,
		r.area,
		r.discontinue_reason_category,
		r.discontinued_reason,
		r.again_discontinue_reason_category,
		r.again_discontinued_reason,
		r.outcome,
	].some((v) => (v || "").toLowerCase().includes(q))
}

export type RejoinedSort =
	| "rejoin_desc"
	| "rejoin_asc"
	| "disc_desc"
	| "gap_desc"
	| "gap_asc"
	| "standard"
	| "name"

export const SORTS: { key: RejoinedSort; label: string }[] = [
	{ key: "rejoin_desc", label: "Newest rejoin" },
	{ key: "rejoin_asc", label: "Oldest rejoin" },
	{ key: "disc_desc", label: "Latest discontinued" },
	{ key: "gap_desc", label: "Longest gap" },
	{ key: "gap_asc", label: "Shortest gap" },
	{ key: "standard", label: "Standard" },
	{ key: "name", label: "Name" },
]

export function sortRows(rows: RejoinedRow[], sort: RejoinedSort, standardOrder: string[] = []): RejoinedRow[] {
	const name = (r: RejoinedRow) => (r.student_name || "").toUpperCase()
	const byName = (a: RejoinedRow, b: RejoinedRow) => name(a).localeCompare(name(b))
	const std = (r: RejoinedRow) => {
		const i = standardOrder.indexOf(r.standard)
		return i === -1 ? 999 : i
	}
	const gap = (r: RejoinedRow, fallback: number) => (r.gap_days !== null && r.gap_days >= 0 ? r.gap_days : fallback)

	const cmp: Record<RejoinedSort, (a: RejoinedRow, b: RejoinedRow) => number> = {
		rejoin_desc: (a, b) => (b.rejoined_date || "").localeCompare(a.rejoined_date || "") || byName(a, b),
		rejoin_asc: (a, b) => (a.rejoined_date || "").localeCompare(b.rejoined_date || "") || byName(a, b),
		disc_desc: (a, b) => (b.discontinued_date || "").localeCompare(a.discontinued_date || "") || byName(a, b),
		gap_desc: (a, b) => gap(b, -1) - gap(a, -1) || byName(a, b),
		gap_asc: (a, b) => gap(a, 999999) - gap(b, 999999) || byName(a, b),
		standard: (a, b) => std(a) - std(b) || a.standard.localeCompare(b.standard) || byName(a, b),
		name: byName,
	}
	return [...rows].sort(cmp[sort])
}

export function gapLabel(days: number | null): string {
	if (days === null || days < 0) return "–"
	if (days === 0) return "Same day"
	if (days === 1) return "1 day"
	return `${days} days`
}

export function ordinal(n: number): string {
	const rem100 = n % 100
	if (rem100 >= 11 && rem100 <= 13) return `${n}th`
	const suffix = { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th"
	return `${n}${suffix}`
}

export function outcomeClass(r: RejoinedRow): string {
	if (r.discontinued_again) return "is-disc-again"
	if (!r.is_latest) return "is-rejoined-again"
	if (r.current_status === "Active") return "is-active"
	if (r.current_status === "Suspended") return "is-suspended"
	return "is-muted"
}

export function rejoinedCsv(d: RejoinedReport, shown: RejoinedRow[]): Cell[][] {
	const s = d.summary
	const out: Cell[][] = [
		["Total Rejoins", "Unique Students", "Still Active", "Discontinued Again", "Retention %", "Avg Gap (Days)"],
		[s.total_rejoins, s.unique_students, s.still_active, s.discontinued_again, s.retention_pct ?? "", s.avg_gap_days ?? ""],
		[],
	]

	if (d.by_standard.length) {
		out.push(["STANDARD WISE"])
		out.push(["Standard", "Rejoins", "Unique Students", "Still Active", "Discontinued Again", "Avg Gap (Days)"])
		for (const x of d.by_standard) {
			out.push([x.standard, x.rejoined, x.students, x.active, x.discontinued_again, x.avg_gap_days ?? ""])
		}
		out.push([])
	}

	if (d.by_reason.length) {
		out.push(["DISCONTINUE REASON WISE"])
		out.push(["Reason Category", "Count"])
		for (const x of d.by_reason) out.push([x.label, x.count])
		out.push([])
	}

	out.push(["RE-JOIN STUDENT DETAILS"])
	out.push([
		"S.No",
		"Rejoin Log",
		"Student ID",
		"Student Name",
		"Standard",
		"Group",
		"Batch",
		"Gender",
		"Admission Date",
		"Discontinued Date",
		"Rejoined Date",
		"Gap (Days)",
		"Rejoin #",
		"Discontinue Reason Category",
		"Discontinue Reason Details",
		"Current Outcome",
		"Re-Discontinued Date",
		"Re-Discontinue Reason",
		"Father Name",
		"Mobile",
		"School",
		"Area",
		"Monthly Fee",
	])
	shown.forEach((r, i) => {
		const againReason = [r.again_discontinue_reason_category, r.again_discontinued_reason].filter(Boolean).join(" - ")
		out.push([
			i + 1,
			r.rejoin_log,
			r.student,
			r.student_name,
			r.standard,
			r.group,
			r.batch,
			r.gender,
			date(r.admission_date),
			date(r.discontinued_date),
			date(r.rejoined_date),
			r.gap_days ?? "",
			r.total_rejoins > 1 ? `${r.rejoin_number}/${r.total_rejoins}` : "1",
			r.discontinue_reason_category,
			r.discontinued_reason,
			r.outcome,
			date(r.again_discontinued_date),
			againReason,
			r.father_name,
			r.mobile,
			r.school,
			r.area,
			r.monthly_fee ?? "",
		])
	})
	return out
}
