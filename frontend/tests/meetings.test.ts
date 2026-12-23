import { describe, expect, it } from "vitest"

import type { MeetingReport, MeetingRow } from "@/api/types"
import { NO_PICK, matches, meetingsCsv, reason, sortRows, stage } from "@/lib/meetings"
import { reportByPath, reportsOf } from "@/lib/reports"

const row = (over: Partial<MeetingRow>): MeetingRow => ({
	kind: "mistakes",
	student: "BB-STU-0001",
	student_name: "R.KAVYA",
	standard: "10TH",
	std_label: "10th STD",
	batch: "I",
	gender: "Girls",
	month: "2026-12",
	month_label: "Dec 2026",
	month_start: "2026-12-01",
	missed: false,
	count: 6,
	categories: [{ category: "test", count: 6 }, { category: "study", count: 5 }],
	absent: null,
	late: null,
	call_done: true,
	informed: false,
	informed_on: null,
	days_waiting: null,
	record: "MIS-2026-12-BB-STU-0001",
	record_status: "Open",
	father_name: "Ravi",
	mother_name: null,
	mobile: "9876543210",
	meetings: 1,
	...over,
})

describe("matches", () => {
	it("filters by kind, standard, month and show", () => {
		expect(matches(row({}), NO_PICK)).toBe(true)
		expect(matches(row({}), { ...NO_PICK, kind: "attendance" })).toBe(false)
		expect(matches(row({}), { ...NO_PICK, standard: "9TH" })).toBe(false)
		expect(matches(row({}), { ...NO_PICK, month: "2026-11" })).toBe(false)
		expect(matches(row({ informed: true }), { ...NO_PICK, show: "not_informed" })).toBe(false)
		expect(matches(row({}), { ...NO_PICK, show: "informed" })).toBe(false)
		expect(matches(row({}), { ...NO_PICK, show: "missed" })).toBe(false)
		expect(matches(row({ missed: true }), { ...NO_PICK, show: "pending" })).toBe(false)
		expect(matches(row({}), { ...NO_PICK, show: "repeat" })).toBe(false)
		expect(matches(row({ meetings: 2 }), { ...NO_PICK, show: "repeat" })).toBe(true)
	})

	it("searches name, parent and mobile", () => {
		expect(matches(row({}), { ...NO_PICK, search: "kavya" })).toBe(true)
		expect(matches(row({}), { ...NO_PICK, search: "ravi" })).toBe(true)
		expect(matches(row({}), { ...NO_PICK, search: "98765" })).toBe(true)
		expect(matches(row({}), { ...NO_PICK, search: "zzz" })).toBe(false)
	})
})

describe("sortRows", () => {
	const a = row({ student: "A", student_name: "ANU", month: "2026-11", standard: "10TH", count: 5 })
	const b = row({ student: "B", student_name: "BALA", month: "2026-12", standard: "9TH", count: 8 })
	const c = row({ student: "C", student_name: "CHITRA", month: "2026-12", standard: "10TH", count: 6 })
	const order = ["9TH", "10TH"]

	it("orders newest month first, standards in order within a month", () => {
		expect(sortRows([a, c, b], "month_desc", order).map((r) => r.student)).toEqual(["B", "C", "A"])
		expect(sortRows([b, c, a], "month_asc", order).map((r) => r.student)).toEqual(["A", "B", "C"])
	})

	it("sorts by count, standard and name", () => {
		expect(sortRows([a, b, c], "count", order).map((r) => r.student)).toEqual(["B", "C", "A"])
		expect(sortRows([a, b, c], "standard", order).map((r) => r.student)).toEqual(["B", "A", "C"])
		expect(sortRows([c, b, a], "name", order).map((r) => r.student)).toEqual(["A", "B", "C"])
	})
})

describe("reason and stage", () => {
	it("explains why the parents were called in", () => {
		expect(reason(row({}))).toBe("Test 6, Study 5")
		expect(reason(row({ kind: "attendance", categories: [], absent: 4, late: 2, count: 6 }))).toBe("4 Absent + 2 Late")
		expect(reason(row({ kind: "attendance", categories: [], absent: 5, late: 0, count: 5 }))).toBe("5 Absent")
	})

	it("names the next step", () => {
		expect(stage(row({}))).toBe("Inform parents")
		expect(stage(row({ informed: true }))).toBe("Awaiting meeting")
		expect(stage(row({ informed: true, missed: true }))).toBe("Parents did not come")
	})
})

describe("meetingsCsv", () => {
	it("writes only elapsed months and one line per meeting", () => {
		const counts = { total: 1, mistakes: 1, attendance: 0 }
		const d = {
			columns: [
				{ key: "2026-12", label: "DEC", month: "December", year: 2026 },
				{ key: "2027-01", label: "JAN", month: "January", year: 2027 },
			],
			standards: [{ key: "10TH", label: "10TH STD", ...counts, values: { "2026-12": counts, "2027-01": null } }],
			totals: { ...counts, values: { "2026-12": counts, "2027-01": null }, students: 1, not_informed: 1, missed: 0 },
		} as unknown as MeetingReport
		const out = meetingsCsv(d, [row({})])
		expect(out[1]).toEqual(["STD", "DEC", "Mistakes", "Absent / Late", "Total"])
		expect(out[2]).toEqual(["10TH STD", 1, 1, 0, 1])
		expect(out[out.length - 1][8]).toBe("Test 6, Study 5")
	})
})

describe("registry", () => {
	it("puts the report under TL Call Works", () => {
		const r = reportByPath("tl", "parent-meeting-not-done")
		expect(r?.key).toBe("tl_meeting_not_done")
		expect(r?.group).toBe("TL Call Works")
		expect(reportsOf("tl")[0].group).toBeUndefined()
	})
})
