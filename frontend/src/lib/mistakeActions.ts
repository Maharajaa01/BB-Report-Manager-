/**
 * TL Call Works: 3+ / 5+ / 10+ Mistakes and Action Not Taken (pure helpers, so they are tested).
 *
 * Every category is counted on its own. A student is banded by the highest *single* selected category,
 * never by the total: Attendance 1 + Behaviour 1 + Study 1 is not 3. Bands do not overlap: 3+ = 3-4,
 * 5+ = 5-9, 10+ = 10 or more, so a student sits on the sheet for the action due now.
 */
import type { MistakeActionReport, MistakeActionRow, MistakeCategory } from "@/api/types"
import type { Cell } from "@/lib/csv"

export const CATEGORIES: { key: MistakeCategory; label: string }[] = [
	{ key: "test", label: "Test" },
	{ key: "study", label: "Study" },
	{ key: "behaviour", label: "Behaviour" },
	{ key: "attendance", label: "Attendance" },
]

export const CATEGORY_LABEL: Record<MistakeCategory, string> = {
	test: "Test",
	study: "Study",
	behaviour: "Behaviour",
	attendance: "Attendance",
}

const MISTAKE_KEYS = ["test", "study", "behaviour"] as const
export type Band = 0 | 3 | 5 | 10
export const BANDS: Exclude<Band, 0>[] = [3, 5, 10]

/** The sheet a report key draws: one band, or every band with something still owed. */
export type Sheet = Exclude<Band, 0> | "not_taken"

export const SHEET_OF: Record<string, Sheet> = {
	tl_mistakes_3: 3,
	tl_mistakes_5: 5,
	tl_mistakes_10: 10,
	tl_action_not_taken: "not_taken",
}

export const bandLabel = (b: Band) => (b === 3 ? "3+ (3–4)" : b === 5 ? "5+ (5–9)" : b === 10 ? "10+" : "–")

export function band(count: number): Band {
	if (count >= 10) return 10
	if (count >= 5) return 5
	if (count >= 3) return 3
	return 0
}

/** Categories in play: none picked means all four. */
export const selected = (cats: MistakeCategory[]): MistakeCategory[] => (cats.length ? cats : CATEGORIES.map((c) => c.key))

/** The highest single selected category. */
export function worst(r: MistakeActionRow, cats: MistakeCategory[]): { category: MistakeCategory; count: number } {
	let best: { category: MistakeCategory; count: number } = { category: selected(cats)[0], count: 0 }
	for (const c of selected(cats)) if (r.counts[c] > best.count) best = { category: c, count: r.counts[c] }
	return best
}

export const rowBand = (r: MistakeActionRow, cats: MistakeCategory[]): Band => band(worst(r, cats).count)

export type Track = "mistakes" | "attendance"

export interface Action {
	track: Track
	label: string
}

/**
 * What the counts demand and is not on file yet. The Test / Study / Behaviour actions follow the highest
 * selected mistake category (one Student Mistake Record holds them); the attendance ones follow the
 * Absent / Late days (Attendance Calls / Attendance Parent Meeting).
 */
export function pending(r: MistakeActionRow, cats: MistakeCategory[]): Action[] {
	const sel = selected(cats)
	const out: Action[] = []

	const mistakeCats = MISTAKE_KEYS.filter((c) => sel.includes(c))
	const m = Math.max(0, ...mistakeCats.map((c) => r.counts[c]))
	const rec = r.mistakes
	const add = (track: Track, label: string) => out.push({ track, label })
	if (m >= 3) {
		if (!rec?.call_done) add("mistakes", "Call home")
		if (m >= 5) {
			if (!rec?.informed) add("mistakes", "Inform parents")
			if (!rec?.meeting_done) add("mistakes", "Parent meeting")
			else if (!rec.photo) add("mistakes", "Meeting photo")
		}
		const unreviewed = mistakeCats.filter((c) => r.counts[c] >= 10 && !rec?.reviewed[c])
		if (unreviewed.length) add("mistakes", `Review ${unreviewed.map((c) => CATEGORY_LABEL[c]).join(", ")}`)
	}

	const a = sel.includes("attendance") ? r.counts.attendance : 0
	const att = r.attendance
	if (a >= 3) {
		if (!att?.call_done) add("attendance", "Attendance call")
		if (a >= 5) {
			if (!att?.informed) add("attendance", "Inform parents (attendance)")
			if (!att?.meeting_done) add("attendance", "Attendance meeting")
			else if (!att.photo) add("attendance", "Attendance meeting photo")
		}
	}
	return out
}

/** "Test 6, Attendance 4": the selected categories with mistakes, highest first. */
export function breakdown(r: MistakeActionRow, cats: MistakeCategory[]): string {
	return selected(cats)
		.filter((c) => r.counts[c] > 0)
		.sort((x, y) => r.counts[y] - r.counts[x])
		.map((c) => `${CATEGORY_LABEL[c]} ${r.counts[c]}`)
		.join(", ")
}

/** Rows that belong on the sheet, before the toolbar's narrowing. */
export function onSheet(r: MistakeActionRow, sheet: Sheet, cats: MistakeCategory[]): boolean {
	const b = rowBand(r, cats)
	if (sheet === "not_taken") return b > 0 && pending(r, cats).length > 0
	return b === sheet
}

export type ActionShow = "all" | "pending" | "done"

export interface ActionPick {
	show: ActionShow
	standard: string
	month: string
	search: string
}

export const NO_PICK: ActionPick = { show: "all", standard: "", month: "", search: "" }

export function matches(r: MistakeActionRow, p: ActionPick, cats: MistakeCategory[]): boolean {
	if (p.standard && r.standard !== p.standard) return false
	if (p.month && r.month !== p.month) return false
	if (p.show !== "all") {
		const owed = pending(r, cats).length > 0
		if (p.show === "pending" ? !owed : owed) return false
	}
	const q = p.search.trim().toLowerCase()
	if (!q) return true
	return [r.student_name, r.student, r.std_label, r.batch, r.father_name, r.mother_name, r.mobile, r.mistakes?.record]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export type ActionSort = "count" | "month_desc" | "standard" | "name"

export const SORTS: { key: ActionSort; label: string }[] = [
	{ key: "count", label: "Highest count" },
	{ key: "month_desc", label: "Newest month" },
	{ key: "standard", label: "Standard" },
	{ key: "name", label: "Name" },
]

export function sortRows(rows: MistakeActionRow[], sort: ActionSort, cats: MistakeCategory[], standardOrder: string[] = []): MistakeActionRow[] {
	const name = (r: MistakeActionRow) => (r.student_name || "").toUpperCase()
	const std = (r: MistakeActionRow) => {
		const i = standardOrder.indexOf(r.standard)
		return i === -1 ? 999 : i
	}
	const byName = (a: MistakeActionRow, b: MistakeActionRow) => name(a).localeCompare(name(b))
	const byStd = (a: MistakeActionRow, b: MistakeActionRow) => std(a) - std(b) || byName(a, b)
	const count = (r: MistakeActionRow) => worst(r, cats).count
	const cmp: Record<ActionSort, (a: MistakeActionRow, b: MistakeActionRow) => number> = {
		count: (a, b) => count(b) - count(a) || b.month.localeCompare(a.month) || byStd(a, b),
		month_desc: (a, b) => b.month.localeCompare(a.month) || byStd(a, b),
		standard: (a, b) => byStd(a, b) || b.month.localeCompare(a.month),
		name: (a, b) => byName(a, b) || b.month.localeCompare(a.month),
	}
	return [...rows].sort(cmp[sort])
}

export interface StdCounts {
	key: string
	label: string
	/** Students in each band. */
	3: number
	5: number
	10: number
	/** Of those, still owing an action. */
	not_taken: number
}

/** STD x band counts of the given rows (every band, so the sheet can show where the others sit). */
export function stdCounts(d: MistakeActionReport, rows: MistakeActionRow[], cats: MistakeCategory[]): { standards: StdCounts[]; total: StdCounts } {
	const blank = (key: string, label: string): StdCounts => ({ key, label, 3: 0, 5: 0, 10: 0, not_taken: 0 })
	const by = new Map(d.standards.map((s) => [s.key, blank(s.key, s.label)]))
	const total = blank("", "TOTAL")
	for (const r of rows) {
		const b = rowBand(r, cats)
		if (!b) continue
		const owed = pending(r, cats).length > 0
		for (const t of [by.get(r.standard), total]) {
			if (!t) continue
			t[b] += 1
			if (owed) t.not_taken += 1
		}
	}
	return { standards: [...by.values()], total }
}

export function actionsCsv(rows: MistakeActionRow[], cats: MistakeCategory[]): Cell[][] {
	return [
		[
			"S.No", "Month", "Student ID", "Student Name", "STD", "Batch", "Gender", "Band", "Highest Category",
			"Test", "Study", "Behaviour", "Attendance", "Action Not Taken", "Mistake Record", "Father", "Mother", "Mobile",
		],
		...rows.map((r, i): Cell[] => {
			const w = worst(r, cats)
			return [
				i + 1, r.month_label, r.student, r.student_name, r.std_label, r.batch, r.gender, bandLabel(band(w.count)),
				`${CATEGORY_LABEL[w.category]} ${w.count}`, r.counts.test, r.counts.study, r.counts.behaviour, r.counts.attendance,
				pending(r, cats).map((a) => a.label).join("; ") || "All done", r.mistakes?.record, r.father_name, r.mother_name, r.mobile,
			]
		}),
	]
}
