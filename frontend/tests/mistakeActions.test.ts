import { describe, expect, it } from "vitest"

import type { MistakeActionReport, MistakeActionRow } from "@/api/types"
import { NO_PICK, band, breakdown, matches, onSheet, pending, sortRows, stdCounts, worst } from "@/lib/mistakeActions"
import { reportByPath } from "@/lib/reports"

const rec = (over = {}) => ({
	record: "MIS-2026-12-BB-STU-0001",
	status: "Open",
	call_done: false,
	called_on: null,
	informed: false,
	informed_on: null,
	meeting_done: false,
	meeting_on: null,
	photo: false,
	reviewed: { test: false, study: false, behaviour: false },
	...over,
})

const row = (over: Partial<MistakeActionRow>): MistakeActionRow => ({
	student: "BB-STU-0001",
	student_name: "R.KAVYA",
	standard: "10TH",
	std_label: "10th",
	batch: "I",
	gender: "Girls",
	month: "2026-12",
	month_label: "Dec 2026",
	month_start: "2026-12-01",
	missed: false,
	counts: { test: 0, study: 0, behaviour: 0, attendance: 0 },
	absent: null,
	late: null,
	mistakes: rec(),
	attendance: null,
	father_name: "Ravi",
	mother_name: null,
	mobile: "9876543210",
	...over,
})

describe("band", () => {
	it("does not overlap", () => {
		expect([0, 2, 3, 4, 5, 9, 10, 14].map(band)).toEqual([0, 0, 3, 3, 5, 5, 10, 10])
	})

	it("uses the highest single category, never the total", () => {
		const r = row({ counts: { test: 1, study: 1, behaviour: 1, attendance: 1 } })
		expect(worst(r, []).count).toBe(1)
		expect(onSheet(r, 3, [])).toBe(false)
		const s = row({ counts: { test: 2, study: 6, behaviour: 3, attendance: 0 } })
		expect(onSheet(s, 5, [])).toBe(true)
		expect(onSheet(s, 3, [])).toBe(false)
		// Picking only Behaviour moves the student to the 3+ sheet.
		expect(onSheet(s, 3, ["behaviour"])).toBe(true)
		expect(onSheet(s, 3, ["test"])).toBe(false)
	})
})

describe("pending", () => {
	it("asks for the steps of the band reached", () => {
		expect(pending(row({ counts: { test: 3, study: 0, behaviour: 0, attendance: 0 } }), []).map((a) => a.label)).toEqual(["Call home"])
		expect(
			pending(row({ counts: { test: 6, study: 0, behaviour: 0, attendance: 0 }, mistakes: rec({ call_done: true, informed: true, meeting_done: true }) }), []).map((a) => a.label),
		).toEqual(["Meeting photo"])
		expect(
			pending(row({ counts: { test: 11, study: 10, behaviour: 2, attendance: 0 }, mistakes: rec({ call_done: true, informed: true, meeting_done: true, photo: true, reviewed: { test: true, study: false, behaviour: false } }) }), []).map((a) => a.label),
		).toEqual(["Review Study"])
	})

	it("checks attendance against its own call and meeting", () => {
		const att = { meeting: null, called: 0, call_done: false, informed: false, informed_on: null, meeting_done: false, photo: false }
		const r = row({ mistakes: null, counts: { test: 0, study: 0, behaviour: 0, attendance: 5 }, attendance: att })
		expect(pending(r, []).map((a) => a.track)).toEqual(["attendance", "attendance", "attendance"])
		expect(pending(r, ["study"])).toEqual([])
		const done = row({ mistakes: null, counts: { test: 0, study: 0, behaviour: 0, attendance: 4 }, attendance: { ...att, call_done: true } })
		expect(onSheet(done, "not_taken", [])).toBe(false)
		expect(onSheet(done, 3, [])).toBe(true)
	})
})

describe("filters and counts", () => {
	const a = row({ student: "A", student_name: "ANU", counts: { test: 3, study: 0, behaviour: 0, attendance: 0 } })
	const b = row({ student: "B", student_name: "BALA", standard: "9TH", counts: { test: 0, study: 7, behaviour: 0, attendance: 0 }, mistakes: rec({ call_done: true, informed: true, meeting_done: true, photo: true }) })

	it("narrows by show, standard and search", () => {
		expect(matches(a, { ...NO_PICK, show: "pending" }, [])).toBe(true)
		expect(matches(b, { ...NO_PICK, show: "pending" }, [])).toBe(false)
		expect(matches(b, { ...NO_PICK, show: "done" }, [])).toBe(true)
		expect(matches(a, { ...NO_PICK, standard: "9TH" }, [])).toBe(false)
		expect(matches(a, { ...NO_PICK, search: "ravi" }, [])).toBe(true)
	})

	it("sorts by highest category and counts STD x band", () => {
		expect(sortRows([a, b], "count", []).map((r) => r.student)).toEqual(["B", "A"])
		const d = { standards: [{ key: "9TH", label: "9TH" }, { key: "10TH", label: "10TH" }] } as MistakeActionReport
		const g = stdCounts(d, [a, b], [])
		expect(g.total).toMatchObject({ 3: 1, 5: 1, 10: 0, not_taken: 1 })
		expect(g.standards[0]).toMatchObject({ key: "9TH", 5: 1, not_taken: 0 })
		expect(breakdown(row({ counts: { test: 2, study: 5, behaviour: 0, attendance: 3 } }), [])).toBe("Study 5, Attendance 3, Test 2")
	})

	it("registers the four TL sheets", () => {
		for (const p of ["mistakes-3-plus", "mistakes-5-plus", "mistakes-10-plus", "action-not-taken"]) {
			expect(reportByPath("tl", p)?.ready).toBe(true)
		}
	})
})
