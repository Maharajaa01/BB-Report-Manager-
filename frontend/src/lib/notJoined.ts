/** Enquired - Not Joined helpers: quick filters, search and sorting (pure, so they are tested). */
import type { NotJoinedRow } from "@/api/types"

export type Show = "all" | "follow_up_due" | "never_called" | "possible_joined"

export const SHOW: { key: Show; label: string; hint: string }[] = [
	{ key: "all", label: "All", hint: "" },
	{ key: "follow_up_due", label: "Follow-up due", hint: "Not Lost, follow-up date today or earlier" },
	{ key: "never_called", label: "Never called", hint: "No call in the enquiry's call log" },
	{ key: "possible_joined", label: "Mobile matches a student", hint: "Same mobile number as an existing student" },
]

/** Follow-up date reached and the enquiry is still being worked (not Lost). */
export const followUpDue = (r: NotJoinedRow, today: string) =>
	r.status !== "Lost" && !!r.next_follow_up_date && r.next_follow_up_date <= today

export function matches(r: NotJoinedRow, show: Show, status: string, search: string, today: string): boolean {
	if (status && r.status !== status) return false
	if (show === "follow_up_due" && !followUpDue(r, today)) return false
	if (show === "never_called" && r.calls > 0) return false
	if (show === "possible_joined" && !r.matched_student) return false
	const q = search.trim().toLowerCase()
	if (!q) return true
	return [r.applicant_name, r.enquiry, r.father_name, r.mobile, r.school, r.area, r.standard, r.source, r.remarks, r.matched_student, r.matched_student_name]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export type NotJoinedSort = "date_desc" | "date_asc" | "standard" | "name" | "follow_up"

export const SORTS: { key: NotJoinedSort; label: string }[] = [
	{ key: "date_desc", label: "Newest enquiry" },
	{ key: "date_asc", label: "Oldest enquiry" },
	{ key: "follow_up", label: "Next follow-up" },
	{ key: "standard", label: "Standard" },
	{ key: "name", label: "Name" },
]

export function sortRows(rows: NotJoinedRow[], sort: NotJoinedSort, standardOrder: string[] = []): NotJoinedRow[] {
	const name = (r: NotJoinedRow) => (r.applicant_name || "").toUpperCase()
	const d = (r: NotJoinedRow) => r.enquiry_date || ""
	const std = (r: NotJoinedRow) => {
		const i = standardOrder.indexOf(r.standard)
		return i === -1 ? 999 : i
	}
	const byName = (a: NotJoinedRow, b: NotJoinedRow) => name(a).localeCompare(name(b))
	const cmp: Record<NotJoinedSort, (a: NotJoinedRow, b: NotJoinedRow) => number> = {
		date_desc: (a, b) => d(b).localeCompare(d(a)) || byName(a, b),
		date_asc: (a, b) => d(a).localeCompare(d(b)) || byName(a, b),
		// Dated follow-ups first (earliest on top), then the rest by newest enquiry.
		follow_up: (a, b) => {
			const fa = a.next_follow_up_date || "9999"
			const fb = b.next_follow_up_date || "9999"
			return fa.localeCompare(fb) || d(b).localeCompare(d(a)) || byName(a, b)
		},
		standard: (a, b) => std(a) - std(b) || a.standard.localeCompare(b.standard) || byName(a, b),
		name: byName,
	}
	return [...rows].sort(cmp[sort])
}

/** {status: count}, in the order given, for the rows shown. */
export function statusCounts(rows: NotJoinedRow[], order: string[]): { status: string; count: number }[] {
	const counts = new Map<string, number>()
	for (const r of rows) counts.set(r.status, (counts.get(r.status) || 0) + 1)
	const keys = [...order.filter((s) => counts.has(s)), ...[...counts.keys()].filter((s) => !order.includes(s)).sort()]
	return keys.map((status) => ({ status, count: counts.get(status)! }))
}
