import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"

import type { BirthdayStudent } from "@/api/types"
import BirthdayCard from "@/components/BirthdayCard.vue"
import { cleanName, dayMonth, groupStudents, initials, matches, sortStudents, whatsappLink, whenLabel } from "@/lib/birthdays"
import { reportByPath } from "@/lib/reports"

const student = (over: Partial<BirthdayStudent>): BirthdayStudent => ({
	student: "BB-2026-0001",
	student_name: "R.DEVI SREE",
	standard: "9TH",
	gender: "Girls",
	batch: "A",
	school: "Govt School",
	blood_group: "O+",
	father_name: "Ravi",
	mother_name: null,
	mobile: "9884163611",
	whatsapp: "919884163611",
	date_of_birth: "2012-12-21",
	birth_month: 12,
	birth_day: 21,
	next_birthday: "2026-12-21",
	days_until: 1,
	days_since: 364,
	turns: 14,
	photo: "abc123",
	...over,
})

describe("birthday helpers", () => {
	it("labels how near the birthday is", () => {
		expect(whenLabel({ days_until: 0, days_since: 0 })).toBe("Today")
		expect(whenLabel({ days_until: 1, days_since: 364 })).toBe("Tomorrow")
		expect(whenLabel({ days_until: 364, days_since: 1 })).toBe("Yesterday")
		expect(whenLabel({ days_until: 361, days_since: 4 })).toBe("4 days ago")
		expect(whenLabel({ days_until: 12, days_since: 353 })).toBe("In 12 days")
		expect(whenLabel({ days_until: 200, days_since: 165 })).toBe("")
	})

	it("formats names and dates", () => {
		expect(dayMonth("2012-03-04")).toBe("4 Mar")
		expect(cleanName("C.M.KANEESHKHA [C.S]")).toBe("C.M.KANEESHKHA")
		expect(initials("DHERAM ADITHYA SUBHANG [C.S]")).toBe("DS")
		expect(initials("R.DEVI SREE")).toBe("RS")
	})

	it("builds a WhatsApp link, adding 91 to 10-digit numbers", () => {
		expect(whatsappLink("98841 63611", "R.DEVI SREE")).toMatch(/^https:\/\/wa\.me\/919884163611\?text=Happy%20Birthday%20Devi!/)
		expect(whatsappLink("919884163611", "X")).toContain("wa.me/919884163611")
		expect(whatsappLink("123", "X")).toBeNull()
		expect(whatsappLink(null, "X")).toBeNull()
	})

	it("filters by range and search", () => {
		const s = student({ days_until: 5 })
		expect(matches(s, "week", "")).toBe(true)
		expect(matches(s, "today", "")).toBe(false)
		expect(matches(student({ days_until: 7 }), "week", "")).toBe(false)
		expect(matches(s, "all", "ravi")).toBe(true)
		expect(matches(s, "all", "nobody")).toBe(false)
	})

	it("groups upcoming birthdays by month and year, keeping later-this-month apart from next year", () => {
		const list = sortStudents(
			[
				student({ student: "a", days_until: 300, birth_month: 10, next_birthday: "2027-10-16" }),
				student({ student: "b", days_until: 1, birth_month: 12, next_birthday: "2026-12-21" }),
				student({ student: "c", days_until: 360, birth_month: 12, next_birthday: "2027-12-15" }),
				student({ student: "d", days_until: 20, birth_month: 1, next_birthday: "2027-01-09" }),
			],
			"upcoming",
		)
		expect(groupStudents(list, "upcoming").map((g) => g.label)).toEqual(["December 2026", "January 2027", "October 2027", "December 2027"])
		const cal = sortStudents(list, "calendar")
		expect(groupStudents(cal, "calendar").map((g) => [g.label, g.students.length])).toEqual([["January", 1], ["October", 1], ["December", 2]])
	})

	it("sorts by standard order", () => {
		const list = [student({ student: "x", standard: "12TH Science" }), student({ student: "y", standard: "6TH" })]
		expect(sortStudents(list, "standard", ["6TH", "9TH", "12TH Science"]).map((s) => s.student)).toEqual(["y", "x"])
	})
})

describe("BirthdayCard", () => {
	it("shows the photo through the proxy, the age and a wishes link", () => {
		const w = mount(BirthdayCard, { props: { s: student({ days_until: 0, days_since: 0 }), tuitionUrl: "https://t.example" } })
		expect(w.find("img").attributes("src")).toBe("/api/method/bb_report_manager.api.dashboard.get_student_photo?student=BB-2026-0001&v=abc123")
		expect(w.classes()).toContain("is-today")
		expect(w.text()).toContain("Turns 14")
		expect(w.find(".bday-wa").attributes("href")).toContain("wa.me/919884163611")
		expect(w.find(".bday-open").attributes("href")).toBe("https://t.example/app/student/BB-2026-0001")
	})

	it("falls back to initials without a photo", () => {
		const w = mount(BirthdayCard, { props: { s: student({ photo: null }), tuitionUrl: "" } })
		expect(w.find("img").exists()).toBe(false)
		expect(w.find(".bday-avatar").text()).toBe("RS")
	})
})

it("Student Birthdays is an Admin report without academic year", () => {
	const r = reportByPath("admin", "birthdays")!
	expect(r.key).toBe("admin_birthdays")
	expect(r.yearless).toBe(true)
})
