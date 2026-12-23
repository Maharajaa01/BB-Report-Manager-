import { describe, expect, it } from "vitest"

import type { RejoinedReport, RejoinedRow } from "@/api/types"
import { NO_PICK, gapLabel, matches, ordinal, outcomeClass, rejoinedCsv, sortRows } from "@/lib/rejoined"
import { reportByPath } from "@/lib/reports"

const row = (over: Partial<RejoinedRow>): RejoinedRow => ({
	rejoin_log: "REJOIN-BB-2026-0001-2026-12-01",
	student: "BB-2026-0001",
	student_name: "KAVYA S",
	standard: "10TH",
	group: null,
	gender: "Girls",
	batch: "II",
	admission_date: "2026-04-16",
	discontinued_date: "2026-10-16",
	rejoined_date: "2026-12-01",
	rejoin_month: "2026-12",
	gap_days: 46,
	days_since_rejoin: 21,
	discontinue_reason_category: "Health Issue",
	discontinued_reason: "Fever and recovery",
	current_status: "Active",
	outcome: "Active",
	is_latest: true,
	rejoin_number: 1,
	total_rejoins: 1,
	discontinued_again: false,
	again_discontinued_date: null,
	again_discontinue_reason_category: null,
	again_discontinued_reason: "",
	father_name: "Suresh",
	mobile: "9876543210",
	school: "Govt School",
	area: "Anna Nagar",
	monthly_fee: 2500,
	scholarship: 0,
	...over,
})

describe("matches", () => {
	it("filters by outcome, standard, month, reason and repeat rejoiners", () => {
		const active = row({})
		const discAgain = row({
			rejoin_log: "R2",
			current_status: "Discontinued",
			outcome: "Discontinued Again",
			discontinued_again: true,
			again_discontinued_date: "2026-12-15",
			again_discontinue_reason_category: "Discipline",
		})
		const multi = row({ rejoin_log: "R3", rejoin_number: 2, total_rejoins: 2 })
		const suspended = row({ rejoin_log: "R4", current_status: "Suspended", outcome: "Suspended" })

		expect(matches(active, { ...NO_PICK, outcome: "active" })).toBe(true)
		expect(matches(discAgain, { ...NO_PICK, outcome: "active" })).toBe(false)
		expect(matches(discAgain, { ...NO_PICK, outcome: "discontinued_again" })).toBe(true)
		expect(matches(multi, { ...NO_PICK, outcome: "multi" })).toBe(true)
		expect(matches(active, { ...NO_PICK, outcome: "multi" })).toBe(false)
		expect(matches(suspended, { ...NO_PICK, outcome: "suspended" })).toBe(true)
		expect(matches(active, { ...NO_PICK, standard: "8TH" })).toBe(false)
		expect(matches(active, { ...NO_PICK, month: "2026-12" })).toBe(true)
		expect(matches(active, { ...NO_PICK, reason: "Health Issue" })).toBe(true)
		expect(matches(active, { ...NO_PICK, reason: "Discipline" })).toBe(false)
	})

	it("searches student, log, reasons, mobile, school and area", () => {
		const r = row({
			again_discontinued_reason: "Late arrival",
			discontinued_again: true,
		})
		expect(matches(r, { ...NO_PICK, search: "kavya" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "REJOIN-BB-2026-0001" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "fever" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "late arrival" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "98765" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "anna nagar" })).toBe(true)
		expect(matches(r, { ...NO_PICK, search: "nomatch" })).toBe(false)
	})
})

describe("sortRows", () => {
	const a = row({ rejoin_log: "A", student_name: "Alpha", rejoined_date: "2026-11-01", discontinued_date: "2026-10-01", gap_days: 31, standard: "10TH" })
	const b = row({ rejoin_log: "B", student_name: "Beta", rejoined_date: "2026-12-01", discontinued_date: "2026-09-01", gap_days: 91, standard: "6TH" })
	const c = row({ rejoin_log: "C", student_name: "Gamma", rejoined_date: "2026-10-28", discontinued_date: "2026-10-20", gap_days: 8, standard: "8TH" })
	const ids = (rs: RejoinedRow[]) => rs.map((r) => r.rejoin_log).join("")

	it("sorts by rejoin date, discontinued date, gap, standard and name", () => {
		expect(ids(sortRows([a, b, c], "rejoin_desc"))).toBe("BAC")
		expect(ids(sortRows([a, b, c], "rejoin_asc"))).toBe("CAB")
		expect(ids(sortRows([a, b, c], "disc_desc"))).toBe("CAB")
		expect(ids(sortRows([a, b, c], "gap_desc"))).toBe("BAC")
		expect(ids(sortRows([a, b, c], "gap_asc"))).toBe("CAB")
		expect(ids(sortRows([a, b, c], "standard", ["6TH", "8TH", "10TH"]))).toBe("BCA")
		expect(ids(sortRows([b, c, a], "name"))).toBe("ABC")
	})
})

describe("helpers", () => {
	it("formats gap days, ordinals and outcome classes", () => {
		expect(gapLabel(null)).toBe("–")
		expect(gapLabel(0)).toBe("Same day")
		expect(gapLabel(1)).toBe("1 day")
		expect(gapLabel(46)).toBe("46 days")
		expect(ordinal(1)).toBe("1st")
		expect(ordinal(2)).toBe("2nd")
		expect(ordinal(3)).toBe("3rd")
		expect(ordinal(4)).toBe("4th")
		expect(ordinal(11)).toBe("11th")
		expect(ordinal(12)).toBe("12th")
		expect(outcomeClass(row({ discontinued_again: true }))).toBe("is-disc-again")
		expect(outcomeClass(row({ is_latest: false }))).toBe("is-rejoined-again")
		expect(outcomeClass(row({ current_status: "Active" }))).toBe("is-active")
		expect(outcomeClass(row({ current_status: "Suspended" }))).toBe("is-suspended")
	})
})

describe("rejoinedCsv", () => {
	it("exports summary, breakdowns and detailed rows", () => {
		const r = row({ discontinued_again: true, again_discontinued_date: "2026-12-20", again_discontinue_reason_category: "Discipline", outcome: "Discontinued Again" })
		const report: RejoinedReport = {
			report: "admin_rejoined",
			title: "RE-JOIN STUDENTS REPORT",
			academic_year: "2026-2027",
			academic_year_label: "2026 - 2027",
			period: "April 2026 - December 2026",
			generated_on: "2026-12-22",
			today: "2026-12-22",
			standards: ["10TH"],
			columns: [],
			summary: {
				total_rejoins: 1,
				unique_students: 1,
				still_active: 0,
				discontinued_again: 1,
				suspended: 0,
				multi_rejoin_students: 0,
				retention_pct: 0,
				avg_gap_days: 46,
				max_gap_days: 46,
			},
			by_month: [],
			by_standard: [{ standard: "10TH", rejoined: 1, students: 1, active: 0, discontinued_again: 1, avg_gap_days: 46 }],
			by_reason: [{ label: "Health Issue", count: 1 }],
			rows: [r],
		}
		const csv = rejoinedCsv(report, [r])
		expect(csv.some((line) => line[0] === "STANDARD WISE")).toBe(true)
		expect(csv.some((line) => line[0] === "DISCONTINUE REASON WISE")).toBe(true)
		expect(csv.some((line) => line[0] === "RE-JOIN STUDENT DETAILS")).toBe(true)
		const detail = csv[csv.length - 1]
		expect(detail[2]).toBe("BB-2026-0001")
		expect(detail[11]).toBe(46)
		expect(detail[15]).toBe("Discontinued Again")
	})
})

describe("report", () => {
	it("is registered on the Admin dashboard with student filters", () => {
		expect(reportByPath("admin", "rejoined-students")).toMatchObject({
			key: "admin_rejoined",
			student: true,
			ready: true,
		})
	})
})
