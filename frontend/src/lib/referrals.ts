/** Student referral helpers: amounts per referrer, period / quick filters and sorting (pure, so they are tested). */
import type { CouponStatus, Referral, Referrer } from "@/api/types"
import { MONTHS } from "@/lib/format"

export interface ReferralTotals {
	/** Distinct students referred (a hand-made coupon has none). */
	students: number
	coupons: number
	earned: number
	used: number
	available: number
	expired: number
	/** Coupons missing from the referrer's coupon table: earned but cannot be redeemed. */
	unlinked: number
	usedCount: number
	availableCount: number
	expiredCount: number
	unlinkedCount: number
	/** Referred students who never got a coupon. */
	noCoupon: number
}

export function totals(referrals: Referral[]): ReferralTotals {
	const t: ReferralTotals = {
		students: new Set(referrals.map((r) => r.referred_student).filter(Boolean)).size,
		coupons: 0, earned: 0, used: 0, available: 0, expired: 0, unlinked: 0,
		usedCount: 0, availableCount: 0, expiredCount: 0, unlinkedCount: 0, noCoupon: 0,
	}
	for (const r of referrals) {
		if (r.status === "no_coupon") {
			t.noCoupon += 1
			continue
		}
		t.coupons += 1
		t.earned += r.amount
		const k = r.status === "used" || r.status === "available" || r.status === "expired" ? r.status : "unlinked"
		t[k] += r.amount
		t[`${k}Count`] += 1
	}
	return t
}

export const STATUS: Record<CouponStatus, { label: string; hint: string }> = {
	used: { label: "Used", hint: "Redeemed on a fee invoice" },
	available: { label: "Available", hint: "Not used yet and still valid" },
	expired: { label: "Expired", hint: "Not used before the valid till date" },
	unlinked: { label: "Not linked", hint: "Missing from the referrer's coupon table, so it cannot be redeemed" },
	no_coupon: { label: "No coupon", hint: "This referral never got a coupon" },
}

/** "2026-08-07" -> "2026-08"; "" when the date is unknown. */
export const periodOf = (r: Referral): string => (r.referred_on || "").slice(0, 7)

/** "2026-08" -> "Aug 2026" */
export function periodLabel(key: string): string {
	const [y, m] = key.split("-").map(Number)
	return `${MONTHS[m - 1].slice(0, 3)} ${y}`
}

/** Months that have a referral, newest first, with how many referrals each. */
export function periods(referrers: Referrer[]): { key: string; label: string; count: number }[] {
	const counts = new Map<string, number>()
	for (const p of referrers) for (const r of p.referrals) {
		const k = periodOf(r)
		if (k) counts.set(k, (counts.get(k) || 0) + 1)
	}
	return [...counts.keys()].sort().reverse().map((key) => ({ key, label: periodLabel(key), count: counts.get(key)! }))
}

/** Referrers with only the referrals made in `period` ("" = all); referrers left with none are dropped. */
export function inPeriod(referrers: Referrer[], period: string): Referrer[] {
	if (!period) return referrers
	return referrers
		.map((p) => ({ ...p, referrals: p.referrals.filter((r) => periodOf(r) === period) }))
		.filter((p) => p.referrals.length)
}

export type Show = "all" | "available" | "used" | "expired" | "issues"

export const SHOW: { key: Show; label: string }[] = [
	{ key: "all", label: "All" },
	{ key: "available", label: "Has balance" },
	{ key: "used", label: "Has used" },
	{ key: "expired", label: "Has expired" },
	{ key: "issues", label: "Needs attention" },
]

export function matches(p: Referrer, show: Show, search: string): boolean {
	const has = (s: CouponStatus) => p.referrals.some((r) => r.status === s)
	if (show === "available" && !has("available")) return false
	if (show === "used" && !has("used")) return false
	if (show === "expired" && !has("expired")) return false
	if (show === "issues" && !has("unlinked") && !has("no_coupon")) return false
	const q = search.trim().toLowerCase()
	if (!q) return true
	return [p.student_name, p.student, p.father_name, p.mobile, p.standard, ...p.referrals.flatMap((r) => [r.referred_name, r.referred_student, r.coupon, r.invoice])]
		.some((v) => (v || "").toLowerCase().includes(q))
}

export type ReferralSort = "referrals" | "earned" | "balance" | "name" | "standard"

export const SORTS: { key: ReferralSort; label: string }[] = [
	{ key: "referrals", label: "Most referrals" },
	{ key: "earned", label: "Most earned" },
	{ key: "balance", label: "Most balance" },
	{ key: "name", label: "Name" },
	{ key: "standard", label: "Standard" },
]

export function sortReferrers(list: Referrer[], sort: ReferralSort, standardOrder: string[] = []): Referrer[] {
	const name = (p: Referrer) => (p.student_name || "").toUpperCase()
	const std = (p: Referrer) => {
		const i = standardOrder.indexOf(p.standard)
		return i === -1 ? 999 : i
	}
	const memo = new Map(list.map((p) => [p.student, totals(p.referrals)]))
	const t = (p: Referrer) => memo.get(p.student)!
	const byName = (a: Referrer, b: Referrer) => name(a).localeCompare(name(b))
	const key: Record<ReferralSort, (a: Referrer, b: Referrer) => number> = {
		referrals: (a, b) => b.referrals.length - a.referrals.length || t(b).earned - t(a).earned || byName(a, b),
		earned: (a, b) => t(b).earned - t(a).earned || byName(a, b),
		balance: (a, b) => t(b).available - t(a).available || byName(a, b),
		name: byName,
		standard: (a, b) => std(a) - std(b) || a.standard.localeCompare(b.standard) || byName(a, b),
	}
	return [...list].sort(key[sort])
}

/** A document on the tuition site. */
export const docLink = (tuitionUrl: string, doctype: string, name: string) =>
	`${tuitionUrl}/app/${doctype}/${encodeURIComponent(name)}`
