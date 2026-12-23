/** TL Promote & Demote helpers: filtering, sorting and CSV rows (pure, so they are tested). */
import type { PromotionReport, PromotionRow, PromotionStatus } from "@/api/types"
import type { Cell } from "@/lib/csv"
import { date } from "@/lib/format"

export interface PromotionPick {
	status: PromotionStatus | ""
	/** Standard key from the STD x month table. */
	standard: string
	/** Month key ("2026-11"). */
	month: string
	/** Only students moved more than once. */
	repeat: boolean
	/** "II>I": one batch move. */
	move: string
	search: string
}

export const NO_PICK: PromotionPick = { status: "", standard: "", month: "", repeat: false, move: "", search: "" }

export const moveKey = (from: string, to: string) => `${from}>${to}`

export function matches(r: PromotionRow, p: PromotionPick): boolean {
	if (p.status && r.status !== p.status) return false
	if (p.standard && r.standard !== p.standard) return false
	if (p.month && r.month !== p.month) return false
	if (p.repeat && r.moves < 2) return false
	if (p.move && moveKey(r.previous_batch, r.new_batch) !== p.move) return false
	const q = p.search.trim().toLowerCase()
	if (!q) return true
	return [r.student_name, r.student, r.std_label, r.reason, r.father_name, r.mobile, r.previous_batch, r.new_batch]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export type PromotionSort = "date_desc" | "date_asc" | "standard" | "name" | "moves"

export const SORTS: { key: PromotionSort; label: string }[] = [
	{ key: "date_desc", label: "Newest first" },
	{ key: "date_asc", label: "Oldest first" },
	{ key: "standard", label: "Standard" },
	{ key: "moves", label: "Most moves" },
	{ key: "name", label: "Name" },
]

export function sortRows(rows: PromotionRow[], sort: PromotionSort, standardOrder: string[] = []): PromotionRow[] {
	const name = (r: PromotionRow) => r.student_name.toUpperCase()
	const byName = (a: PromotionRow, b: PromotionRow) => name(a).localeCompare(name(b))
	const newest = (a: PromotionRow, b: PromotionRow) =>
		b.effective_date.localeCompare(a.effective_date) || String(b.transition).localeCompare(String(a.transition), undefined, { numeric: true })
	const std = (r: PromotionRow) => {
		const i = standardOrder.indexOf(r.standard)
		return i === -1 ? 999 : i
	}
	const cmp: Record<PromotionSort, (a: PromotionRow, b: PromotionRow) => number> = {
		date_desc: newest,
		date_asc: (a, b) => -newest(a, b),
		standard: (a, b) => std(a) - std(b) || byName(a, b) || newest(a, b),
		// A student's moves stay together, newest first.
		moves: (a, b) => b.moves - a.moves || byName(a, b) || newest(a, b),
		name: (a, b) => byName(a, b) || newest(a, b),
	}
	return [...rows].sort(cmp[sort])
}

/** Promoted minus demoted, signed ("+3", "-2", "0"). */
export const net = (c: { promoted: number; demoted: number }) => {
	const n = c.promoted - c.demoted
	return n > 0 ? `+${n}` : String(n)
}

export const statusLabel = (s: PromotionRow["status"]) => (s === "Promotion" ? "Promoted" : s === "Demote" ? "Demoted" : "–")

export function promotionsCsv(d: PromotionReport, rows: PromotionRow[]): Cell[][] {
	const months = d.columns
	const header: Cell[] = ["S.No", "Date", "Student ID", "Student Name", "STD", "Gender", "From Batch", "To Batch", "Status", "Moves", "Batch Now", "Reason", "Father", "Mobile"]
	return [
		["STD WISE & MONTH WISE (Promoted / Demoted)"],
		["STD", ...months.flatMap((m) => [`${m.label} P`, `${m.label} D`]), "Promoted", "Demoted", "Net", "Students"],
		...[...d.standards, { ...d.totals, key: "", label: "TOTAL" }].map((r): Cell[] => [
			r.label,
			...months.flatMap((m): Cell[] => {
				const v = r.values[m.key]
				return v ? [v.promoted, v.demoted] : ["", ""]
			}),
			r.promoted,
			r.demoted,
			net(r),
			r.students,
		]),
		[],
		["BATCH MOVES"],
		["From", "To", "Status", "Students"],
		...d.batch_moves.map((m): Cell[] => [m.from, m.to, m.status, m.count]),
		[],
		["STUDENTS"],
		header,
		...rows.map((r, i): Cell[] => [
			i + 1, date(r.effective_date), r.student, r.student_name, r.std_label, r.gender, r.previous_batch, r.new_batch,
			statusLabel(r.status), r.moves, r.current_batch, r.reason.replace(/\s*\n\s*/g, "; "), r.father_name, r.mobile,
		]),
	]
}
