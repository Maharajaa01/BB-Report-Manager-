import { describe, expect, it } from "vitest"

import type { PromotionReport, PromotionRow } from "@/api/types"
import { NO_PICK, matches, moveKey, net, promotionsCsv, sortRows, statusLabel } from "@/lib/promotions"
import { reportByPath } from "@/lib/reports"

const row = (over: Partial<PromotionRow>): PromotionRow => ({
	transition: 1,
	student: "BB-2026-0001",
	student_name: "MAKISHA.V",
	standard: "6TH",
	std_label: "6th",
	gender: "Girls",
	previous_batch: "II",
	new_batch: "III",
	status: "Demote",
	steps: 1,
	effective_date: "2026-12-16",
	month: "2026-12",
	days_ago: 4,
	reason: "TEST-4 FAIL\nSTUDY INCOMPLETE",
	monthly_fees: null,
	current_batch: "III",
	student_status: "Active",
	mobile: "9876543210",
	father_name: "Vijay",
	moves: 1,
	...over,
})

describe("matches", () => {
	it("filters by status, standard, month, move and repeat", () => {
		const r = row({})
		expect(matches(r, NO_PICK)).toBe(true)
		expect(matches(r, { ...NO_PICK, status: "Promotion" })).toBe(false)
		expect(matches(r, { ...NO_PICK, status: "Demote", standard: "6TH", month: "2026-12" })).toBe(true)
		expect(matches(r, { ...NO_PICK, month: "2026-11" })).toBe(false)
		expect(matches(r, { ...NO_PICK, move: moveKey("II", "III") })).toBe(true)
		expect(matches(r, { ...NO_PICK, move: moveKey("III", "II") })).toBe(false)
		expect(matches(r, { ...NO_PICK, repeat: true })).toBe(false)
		expect(matches(row({ moves: 2 }), { ...NO_PICK, repeat: true })).toBe(true)
	})

	it("searches name, id, reason and mobile", () => {
		for (const q of ["makisha", "0001", "fail", "98765"]) expect(matches(row({}), { ...NO_PICK, search: q })).toBe(true)
		expect(matches(row({}), { ...NO_PICK, search: "xyz" })).toBe(false)
	})
})

describe("sortRows", () => {
	const a = row({ transition: 9, student_name: "B", effective_date: "2026-11-30", standard: "9TH", moves: 1 })
	const b = row({ transition: 10, student_name: "A", effective_date: "2026-12-01", standard: "6TH", moves: 3 })
	const c = row({ transition: 11, student_name: "C", effective_date: "2026-11-30", standard: "10TH", moves: 1 })
	const ids = (rs: PromotionRow[]) => rs.map((r) => r.transition).join(",")

	it("sorts newest first, same day by the later transition", () => {
		expect(ids(sortRows([a, b, c], "date_desc"))).toBe("10,11,9")
		expect(ids(sortRows([a, b, c], "date_asc"))).toBe("9,11,10")
	})
	it("sorts by standard order, most moves and name", () => {
		expect(ids(sortRows([a, b, c], "standard", ["6TH", "9TH", "10TH"]))).toBe("10,9,11")
		expect(ids(sortRows([a, b, c], "moves"))).toBe("10,9,11")
		expect(ids(sortRows([a, b, c], "name"))).toBe("10,9,11")
	})
})

describe("net and labels", () => {
	it("signs the net figure", () => {
		expect(net({ promoted: 5, demoted: 2 })).toBe("+3")
		expect(net({ promoted: 1, demoted: 4 })).toBe("-3")
		expect(net({ promoted: 0, demoted: 0 })).toBe("0")
		expect(statusLabel("Promotion")).toBe("Promoted")
		expect(statusLabel("Demote")).toBe("Demoted")
	})
})

describe("promotionsCsv", () => {
	it("writes the STD x month table, the batch moves and the students", () => {
		const d = {
			columns: [{ key: "2026-11", label: "NOV", month: "November", year: 2026 }, { key: "2026-12", label: "DEC", month: "December", year: 2026 }],
			standards: [{ key: "6TH", label: "6TH", values: { "2026-11": { promoted: 1, demoted: 0 }, "2026-12": null }, promoted: 1, demoted: 0, students: 1 }],
			totals: { values: { "2026-11": { promoted: 1, demoted: 0 }, "2026-12": null }, promoted: 1, demoted: 0, students: 1 },
			batch_moves: [{ from: "III", to: "II", status: "Promotion", count: 1 }],
		} as unknown as PromotionReport
		const out = promotionsCsv(d, [row({})])
		expect(out[1]).toEqual(["STD", "NOV P", "NOV D", "DEC P", "DEC D", "Promoted", "Demoted", "Net", "Students"])
		expect(out[2]).toEqual(["6TH", 1, 0, "", "", 1, 0, "+1", 1])
		expect(out[3][0]).toBe("TOTAL")
		expect(out[out.length - 1]).toContain("TEST-4 FAIL; STUDY INCOMPLETE")
	})
})

describe("report", () => {
	it("is on the TL dashboard as a student report", () => {
		expect(reportByPath("tl", "promote-demote")).toMatchObject({ key: "tl_promotions", student: true, ready: true })
	})
})
