/** Birthday list helpers: labels, quick filters, sorting and grouping (pure, so they are tested). */
import type { BirthdayStudent } from "@/api/types"
import { MONTHS } from "@/lib/format"

export type Quick = "all" | "today" | "week" | "next30"
export type BirthdaySort = "upcoming" | "calendar" | "name" | "standard"

export const QUICK: { key: Quick; label: string }[] = [
	{ key: "all", label: "All" },
	{ key: "today", label: "Today" },
	{ key: "week", label: "Next 7 days" },
	{ key: "next30", label: "Next 30 days" },
]

export const SORTS: { key: BirthdaySort; label: string }[] = [
	{ key: "upcoming", label: "Upcoming first" },
	{ key: "calendar", label: "Calendar (Jan – Dec)" },
	{ key: "name", label: "Name" },
	{ key: "standard", label: "Standard" },
]

/** "Today", "Tomorrow", "In 5 days", "Yesterday", "3 days ago", or "" when far off. */
export function whenLabel(s: Pick<BirthdayStudent, "days_until" | "days_since">): string {
	if (s.days_until === 0) return "Today"
	if (s.days_until === 1) return "Tomorrow"
	if (s.days_since === 1) return "Yesterday"
	if (s.days_since <= 7 && s.days_since < s.days_until) return `${s.days_since} days ago`
	if (s.days_until <= 31) return `In ${s.days_until} days`
	return ""
}

/** "upcoming" (within a week), "today", "past" (this week) or "" -- drives the card badge colour. */
export function whenTone(s: Pick<BirthdayStudent, "days_until" | "days_since">): string {
	if (s.days_until === 0) return "today"
	if (s.days_until <= 7) return "soon"
	if (s.days_since <= 7) return "past"
	return ""
}

/** "2012-03-14" -> "14 Mar" */
export function dayMonth(iso: string): string {
	const [, m, d] = iso.slice(0, 10).split("-").map(Number)
	return `${d} ${MONTHS[m - 1].slice(0, 3)}`
}

export function initials(name: string): string {
	const words = name.replace(/\[.*?\]|\(.*?\)/g, " ").split(/[\s.]+/).filter((w) => /[A-Za-z]/.test(w))
	const pick = words.length > 1 ? [words[0], words[words.length - 1]] : words
	return pick.map((w) => w[0].toUpperCase()).join("") || "?"
}

/** A display name without the "[C.S]" / "[BIO]" group tags some names carry. */
export function cleanName(name: string): string {
	return name.replace(/\s*\[.*?\]\s*/g, " ").replace(/\s+/g, " ").trim()
}

/** wa.me link with a greeting; Indian 10-digit numbers get the 91 prefix. */
export function whatsappLink(phone: string | null, name: string): string | null {
	let digits = (phone || "").replace(/\D/g, "")
	if (digits.length === 11 && digits.startsWith("0")) digits = digits.slice(1)
	if (digits.length === 10) digits = `91${digits}`
	if (digits.length < 11) return null
	// "R.DEVI SREE" -> "Devi": the first word that is not an initial.
	const words = cleanName(name).split(/[\s.]+/).filter(Boolean)
	const word = words.find((w) => w.length > 2) || words[0] || ""
	const first = word.charAt(0).toUpperCase() + word.slice(1).toLowerCase()
	const text = `Happy Birthday ${first}! 🎂🎉 Wishing you a wonderful year ahead full of joy and success. – BB Academy`
	return `https://wa.me/${digits}?text=${encodeURIComponent(text)}`
}

export function matches(s: BirthdayStudent, quick: Quick, search: string): boolean {
	if (quick === "today" && s.days_until !== 0) return false
	if (quick === "week" && s.days_until >= 7) return false
	if (quick === "next30" && s.days_until >= 30) return false
	const q = search.trim().toLowerCase()
	if (!q) return true
	return [s.student_name, s.student, s.father_name, s.standard, s.school]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export function sortStudents(list: BirthdayStudent[], sort: BirthdaySort, standardOrder: string[] = []): BirthdayStudent[] {
	const name = (s: BirthdayStudent) => (s.student_name || "").toUpperCase()
	const std = (s: BirthdayStudent) => {
		const i = standardOrder.indexOf(s.standard)
		return i === -1 ? 999 : i
	}
	const key: Record<BirthdaySort, (a: BirthdayStudent, b: BirthdayStudent) => number> = {
		upcoming: (a, b) => a.days_until - b.days_until || name(a).localeCompare(name(b)),
		calendar: (a, b) => a.birth_month - b.birth_month || a.birth_day - b.birth_day || name(a).localeCompare(name(b)),
		name: (a, b) => name(a).localeCompare(name(b)),
		standard: (a, b) => std(a) - std(b) || a.standard.localeCompare(b.standard) || name(a).localeCompare(name(b)),
	}
	return [...list].sort(key[sort])
}

export interface BirthdayGroup {
	key: string
	label: string
	students: BirthdayStudent[]
}

/** Month groups for the date sorts, one flat group for the others (input already sorted). */
export function groupStudents(list: BirthdayStudent[], sort: BirthdaySort): BirthdayGroup[] {
	if (sort === "name" || sort === "standard") {
		if (!list.length) return []
		return [{ key: "all", label: sort === "name" ? "By name" : "By standard", students: list }]
	}
	const groups: BirthdayGroup[] = []
	for (const s of list) {
		// Upcoming order can hold one month twice (later this month, and next year), so key by year too.
		const key = sort === "upcoming" ? s.next_birthday.slice(0, 7) : String(s.birth_month)
		const label = MONTHS[s.birth_month - 1] + (sort === "upcoming" ? ` ${s.next_birthday.slice(0, 4)}` : "")
		let g = groups[groups.length - 1]
		if (!g || g.key !== key) {
			g = { key, label, students: [] }
			groups.push(g)
		}
		g.students.push(s)
	}
	return groups
}

/** The student's record on the tuition site (Desk on this site when it is local). */
export function studentLink(tuitionUrl: string, student: string): string {
	return `${tuitionUrl}/app/student/${encodeURIComponent(student)}`
}
