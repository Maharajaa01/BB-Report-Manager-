import { describe, expect, it } from "vitest"

import type { NotJoinedRow } from "@/api/types"
import { followUpDue, matches, sortRows, statusCounts } from "@/lib/notJoined"
import { reportByPath } from "@/lib/reports"

const row = (over: Partial<NotJoinedRow>): NotJoinedRow => ({
	enquiry: "BB-ENQ-2026-00001",
	applicant_name: "M.MANOJ KUMAR",
	enquiry_date: "2026-06-10",
	standard: "10TH",
	group: null,
	gender: "Boys",
	status: "Open",
	source: "Walk-in",
	father_name: "Murugan",
	mobile: "9876543210",
	school: "St. Mary's",
	area: "Anna Nagar",
	remarks: null,
	counselling: null,
	parent_response: null,
	next_follow_up_date: null,
	calls: 0,
	last_call_date: null,
	last_call_note: null,
	days_since: 10,
	matched_student: null,
	matched_student_name: null,
	matched_standard: null,
	matched_same_name: false,
	...over,
})

const TODAY = "2026-06-20"

describe("matches", () => {
	it("filters by status and quick filter", () => {
		expect(matches(row({}), "all", "Lost", "", TODAY)).toBe(false)
		expect(matches(row({ calls: 2 }), "never_called", "", "", TODAY)).toBe(false)
		expect(matches(row({ matched_student: "BB-2026-0001" }), "possible_joined", "", "", TODAY)).toBe(true)
		expect(matches(row({}), "possible_joined", "", "", TODAY)).toBe(false)
	})

	it("searches name, mobile and school", () => {
		expect(matches(row({}), "all", "", "manoj", TODAY)).toBe(true)
		expect(matches(row({}), "all", "", "98765", TODAY)).toBe(true)
		expect(matches(row({}), "all", "", "mary", TODAY)).toBe(true)
		expect(matches(row({}), "all", "", "xyz", TODAY)).toBe(false)
	})
})

describe("followUpDue", () => {
	it("is due on or before today, never for Lost", () => {
		expect(followUpDue(row({ next_follow_up_date: TODAY }), TODAY)).toBe(true)
		expect(followUpDue(row({ next_follow_up_date: "2026-06-21" }), TODAY)).toBe(false)
		expect(followUpDue(row({ next_follow_up_date: "2026-06-01", status: "Lost" }), TODAY)).toBe(false)
		expect(followUpDue(row({}), TODAY)).toBe(false)
	})
})

describe("sortRows", () => {
	const a = row({ enquiry: "A", applicant_name: "A", enquiry_date: "2026-05-01", standard: "10TH", next_follow_up_date: "2026-07-01" })
	const b = row({ enquiry: "B", applicant_name: "B", enquiry_date: "2026-06-01", standard: "6TH" })
	const c = row({ enquiry: "C", applicant_name: "C", enquiry_date: "2026-04-01", standard: "8TH", next_follow_up_date: "2026-06-25" })
	const ids = (rs: NotJoinedRow[]) => rs.map((r) => r.enquiry).join("")

	it("sorts by date, follow-up and standard", () => {
		expect(ids(sortRows([a, b, c], "date_desc"))).toBe("BAC")
		expect(ids(sortRows([a, b, c], "date_asc"))).toBe("CAB")
		expect(ids(sortRows([a, b, c], "follow_up"))).toBe("CAB")
		expect(ids(sortRows([a, b, c], "standard", ["6TH", "8TH", "10TH"]))).toBe("BCA")
	})
})

describe("statusCounts", () => {
	it("keeps the given order, unknown statuses last", () => {
		const rs = [row({ status: "Lost" }), row({ status: "Open" }), row({ status: "Open" }), row({ status: "Weird" })]
		expect(statusCounts(rs, ["Open", "Follow-up", "Lost"])).toEqual([
			{ status: "Open", count: 2 },
			{ status: "Lost", count: 1 },
			{ status: "Weird", count: 1 },
		])
	})
})

describe("report", () => {
	it("is on the Admin dashboard without a Batch filter", () => {
		expect(reportByPath("admin", "not-joined")).toMatchObject({ key: "admin_not_joined", batchless: true, student: true })
	})
})
