import { describe, expect, it } from "vitest"

import type { Referral, Referrer } from "@/api/types"
import { inPeriod, matches, periodLabel, periods, sortReferrers, totals } from "@/lib/referrals"
import { reportByPath } from "@/lib/reports"

const ref = (over: Partial<Referral>): Referral => ({
	coupon: "SCC-0001",
	amount: 500,
	status: "used",
	created_on: "2026-08-03",
	valid_till: "2027-04-30",
	used_date: "2026-08-10",
	invoice: "BB-INV-2026-00001",
	invoice_date: "2026-08-10",
	invoice_student: "BB-2026-0001",
	referred_student: "BB-2026-0100",
	referred_name: "M.MANOJ KUMAR",
	referred_standard: "10TH",
	referred_batch: "I",
	referred_status: "Active",
	admission_date: "2026-08-03",
	referred_on: "2026-08-03",
	...over,
})

const referrer = (over: Partial<Referrer>): Referrer => ({
	student: "BB-2026-0001",
	student_name: "T.P.TANISHQ",
	standard: "10TH",
	batch: "I",
	gender: "Boys",
	status: "Active",
	father_name: "Thanaraj",
	mobile: "9094522280",
	referrals: [ref({})],
	...over,
})

describe("totals", () => {
	it("splits the earned amount by coupon status", () => {
		const t = totals([
			ref({ coupon: "A", amount: 500, status: "used" }),
			ref({ coupon: "B", amount: 500, status: "available", referred_student: "BB-2026-0101" }),
			ref({ coupon: "C", amount: 200, status: "expired", referred_student: null }),
			ref({ coupon: "D", amount: 500, status: "unlinked", referred_student: "BB-2026-0102" }),
			ref({ coupon: null, amount: 0, status: "no_coupon", referred_student: "BB-2026-0103" }),
		])
		expect(t).toMatchObject({
			students: 4, coupons: 4, earned: 1700, used: 500, available: 500, expired: 200, unlinked: 500,
			usedCount: 1, availableCount: 1, expiredCount: 1, unlinkedCount: 1, noCoupon: 1,
		})
		expect(t.used + t.available + t.expired + t.unlinked).toBe(t.earned)
	})

	it("counts a student referred twice once", () => {
		expect(totals([ref({ coupon: "A" }), ref({ coupon: "B" })]).students).toBe(1)
	})
})

describe("periods", () => {
	const list = [
		referrer({ referrals: [ref({ referred_on: "2026-08-03" }), ref({ referred_on: "2026-09-09" })] }),
		referrer({ student: "BB-2026-0002", referrals: [ref({ referred_on: "2026-08-20" }), ref({ referred_on: null })] }),
	]

	it("lists referral months newest first, with counts", () => {
		expect(periods(list)).toEqual([
			{ key: "2026-09", label: "Sep 2026", count: 1 },
			{ key: "2026-08", label: "Aug 2026", count: 2 },
		])
		expect(periodLabel("2027-01")).toBe("Jan 2027")
	})

	it("keeps only the period's referrals and drops empty referrers", () => {
		const sep = inPeriod(list, "2026-09")
		expect(sep).toHaveLength(1)
		expect(sep[0].referrals).toHaveLength(1)
		expect(inPeriod(list, "")).toBe(list)
	})
})

describe("matches", () => {
	const p = referrer({ referrals: [ref({ status: "available", coupon: "SCC-0042" })] })

	it("filters by coupon status", () => {
		expect(matches(p, "available", "")).toBe(true)
		expect(matches(p, "used", "")).toBe(false)
		expect(matches(p, "issues", "")).toBe(false)
		expect(matches(referrer({ referrals: [ref({ status: "no_coupon" })] }), "issues", "")).toBe(true)
	})

	it("searches the referrer and the students they referred", () => {
		expect(matches(p, "all", "tanishq")).toBe(true)
		expect(matches(p, "all", "manoj")).toBe(true)
		expect(matches(p, "all", "scc-0042")).toBe(true)
		expect(matches(p, "all", "nobody")).toBe(false)
	})
})

describe("sortReferrers", () => {
	const a = referrer({ student: "A", student_name: "ARUN", referrals: [ref({ status: "available" })] })
	const b = referrer({ student: "B", student_name: "BALA", referrals: [ref({}), ref({ coupon: "X", amount: 200 })] })

	it("sorts by referral count, amount and balance", () => {
		expect(sortReferrers([a, b], "referrals").map((p) => p.student)).toEqual(["B", "A"])
		expect(sortReferrers([a, b], "earned").map((p) => p.student)).toEqual(["B", "A"])
		expect(sortReferrers([b, a], "balance").map((p) => p.student)).toEqual(["A", "B"])
		expect(sortReferrers([b, a], "name").map((p) => p.student)).toEqual(["A", "B"])
	})
})

it("is an Admin sheet without academic year or month filters", () => {
	const r = reportByPath("admin", "referrals")
	expect(r).toMatchObject({ key: "admin_referrals", student: true, yearless: true, monthless: true, ready: true })
})
