<script setup lang="ts">
/**
 * TL Call Works: 3+ / 5+ / 10+ Mistakes and Action Not Taken. One dataset, four sheets: the report key picks
 * the band (or "every band with an action still owed"). Categories are counted one by one, never totalled.
 */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { MistakeActionReport, MistakeActionRow, MistakeCategory } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num } from "@/lib/format"
import {
	type ActionPick,
	type ActionSort,
	BANDS,
	CATEGORIES,
	CATEGORY_LABEL,
	NO_PICK,
	SHEET_OF,
	SORTS,
	actionsCsv,
	band,
	bandLabel,
	breakdown,
	matches,
	onSheet,
	pending,
	sortRows,
	stdCounts,
	worst,
} from "@/lib/mistakeActions"
import { docLink } from "@/lib/referrals"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { apiFilters, summary } = useFilters()
const data = ref<MistakeActionReport | null>(null)
const error = ref("")
const loading = ref(false)
const pick = ref<ActionPick>({ ...NO_PICK })
const sort = ref<ActionSort>("count")
let controller: AbortController | null = null

// Shared by the four sheets, so the category picked carries from one to the next.
const cats = categoryPick

const sheet = computed(() => SHEET_OF[props.report.key] ?? 3)
const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<MistakeActionReport>(props.report.key, sent.value, controller.signal)
		const p = pick.value
		if (p.standard && !data.value.standards.some((s) => s.key === p.standard)) p.standard = ""
		if (p.month && !data.value.columns.some((m) => m.key === p.month)) p.month = ""
	} catch (e) {
		if ((e as Error).name === "AbortError") return
		data.value = null
		error.value = (e as Error).message
	} finally {
		loading.value = false
	}
}

watch(() => JSON.stringify(sent.value), load, { immediate: true })

const tuitionUrl = computed(() => options.data?.tuition_site_url ?? "")
const sheetRows = computed(() => (data.value?.rows ?? []).filter((r) => onSheet(r, sheet.value, cats.value)))
const shown = computed(() =>
	sortRows(
		sheetRows.value.filter((r) => matches(r, pick.value, cats.value)),
		sort.value,
		cats.value,
		(data.value?.standards ?? []).map((s) => s.key),
	),
)
const grid = computed(() => (data.value ? stdCounts(data.value, data.value.rows, cats.value) : null))
const owed = computed(() => sheetRows.value.filter((r) => pending(r, cats.value).length).length)
const students = computed(() => new Set(sheetRows.value.map((r) => r.student)).size)
const perCategory = computed(() =>
	CATEGORIES.filter((c) => !cats.value.length || cats.value.includes(c.key)).map((c) => ({
		...c,
		n: sheetRows.value.filter((r) => worst(r, cats.value).category === c.key).length,
	})),
)

const monthLabel = (key: string) => {
	const m = data.value?.columns.find((c) => c.key === key)
	return m ? `${m.month} ${m.year}` : key
}
const stdLabel = (key: string) => data.value?.standards.find((s) => s.key === key)?.label ?? key
const filtered = computed(() => {
	const p = pick.value
	return !!(p.show !== "all" || p.standard || p.month || p.search)
})

const allCats = () => (cats.value = [])
function toggleCat(c: MistakeCategory) {
	const next = cats.value.includes(c) ? cats.value.filter((x) => x !== c) : [...cats.value, c]
	// Everything ticked is the same as nothing ticked: all categories.
	cats.value = next.length === CATEGORIES.length ? [] : CATEGORIES.map((x) => x.key).filter((k) => next.includes(k))
}
function toggleShow(s: ActionPick["show"]) {
	pick.value.show = pick.value.show === s ? "all" : s
}
const pickStd = (s: string) => (pick.value.standard = pick.value.standard === s ? "" : s)
const reset = () => (pick.value = { ...NO_PICK })

const title = computed(() => (sheet.value === "not_taken" ? "Action Not Taken" : `${sheet.value}+ Mistakes`))
const rule = computed(() => {
	if (sheet.value === 3) return "3 or 4 in one category: call home"
	if (sheet.value === 5) return "5 to 9 in one category: call home + parents informed + parent meeting with photo"
	if (sheet.value === 10) return "10+ in one category: call, parent meeting and the category review"
	return "3+ in one category with an action still not done"
})

const recordLink = (r: MistakeActionRow) => (r.mistakes ? docLink(tuitionUrl.value, "student-mistake-record", r.mistakes.record) : "")
const meetingLink = (r: MistakeActionRow) =>
	r.attendance?.meeting ? docLink(tuitionUrl.value, "attendance-parent-meeting", r.attendance.meeting) : ""

function exportCsv() {
	const d = data.value
	if (!d) return
	const g = grid.value!
	const head: Cell[][] = [
		[d.subtitle],
		[title.value.toUpperCase()],
		[`ACADEMIC YEAR : ${d.academic_year_label}`],
		[summary(props.report)],
		[`Categories: ${cats.value.length ? cats.value.map((c) => CATEGORY_LABEL[c]).join(", ") : "All"}`],
		[`Generated ${date(d.generated_on)}`],
		[],
		["STD WISE"],
		["STD", "3+ (3-4)", "5+ (5-9)", "10+", "Action Not Taken"],
		...[...g.standards, g.total].map((s): Cell[] => [s.label, s[3], s[5], s[10], s.not_taken]),
		[],
		["STUDENTS"],
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(d.period)}`, [...head, ...actionsCsv(shown.value, cats.value)])
}

defineExpose({ refresh: load, exportCsv })
</script>

<script lang="ts">
import { ref as vueRef } from "vue"

import type { MistakeCategory as Cat } from "@/api/types"

const categoryPick = vueRef<Cat[]>([])
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr pm" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ title.toUpperCase() }}</h2>
			<span>{{ data.subtitle }} · Academic Year {{ data.academic_year_label }} · {{ data.period }}</span>
		</header>

		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Mistake category">
				<button type="button" :class="{ active: !cats.length }" @click="allCats">All categories</button>
				<button v-for="c in CATEGORIES" :key="c.key" type="button" :class="{ active: cats.includes(c.key) }" @click="toggleCat(c.key)">
					{{ c.label }}
				</button>
			</div>
		</div>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<button type="button" class="bbr-tile pm-all" :class="{ active: !filtered }" @click="reset">
				<span class="bbr-tile-label">{{ title }}</span>
				<span class="bbr-tile-value">{{ num(sheetRows.length) }}</span>
				<span class="bbr-tile-sub">{{ num(students) }} students · {{ rule }}</span>
			</button>
			<button v-if="sheet !== 'not_taken'" type="button" class="bbr-tile warn" :class="{ active: pick.show === 'pending' }" @click="toggleShow('pending')">
				<span class="bbr-tile-label">Action not taken</span>
				<span class="bbr-tile-value">{{ num(owed) }}</span>
				<span class="bbr-tile-sub">still owing a step</span>
			</button>
			<button v-if="sheet !== 'not_taken'" type="button" class="bbr-tile" :class="{ active: pick.show === 'done' }" @click="toggleShow('done')">
				<span class="bbr-tile-label">Action taken</span>
				<span class="bbr-tile-value">{{ num(sheetRows.length - owed) }}</span>
				<span class="bbr-tile-sub">every step on file</span>
			</button>
			<div v-for="c in perCategory" :key="c.key" class="bbr-tile">
				<span class="bbr-tile-label">{{ c.label }}</span>
				<span class="bbr-tile-value">{{ num(c.n) }}</span>
				<span class="bbr-tile-sub">highest category</span>
			</div>
		</section>

		<section v-if="grid" class="bbr-sheet pd-sheet" :style="{ '--chart-bg': report.bg }">
			<p class="bbr-sheet-year">{{ data.subtitle }}</p>
			<h1 class="bbr-sheet-title">Mistakes &amp; Actions - STD Wise</h1>
			<div class="pd-grid-wrap">
				<table class="pd-grid">
					<thead>
						<tr>
							<th class="c-std">STD</th>
							<th v-for="b in BANDS" :key="b" class="c-month" :class="{ active: sheet === b }">{{ bandLabel(b) }}</th>
							<th class="c-total" :class="{ active: sheet === 'not_taken' }">Action not taken</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="s in grid.standards" :key="s.key" :class="{ active: pick.standard === s.key }">
							<th class="c-std">
								<button type="button" :title="`Show the students of ${s.label}`" @click="pickStd(s.key)">{{ s.label }}</button>
							</th>
							<td v-for="b in BANDS" :key="b" class="c-cell" :class="{ zero: !s[b] }">{{ s[b] || "–" }}</td>
							<td class="c-tot pm-red">{{ s.not_taken || "–" }}</td>
						</tr>
					</tbody>
					<tfoot>
						<tr>
							<th class="c-std">TOTAL</th>
							<td v-for="b in BANDS" :key="b" class="c-cell">{{ grid.total[b] || "–" }}</td>
							<td class="c-tot pm-red">{{ grid.total.not_taken || "–" }}</td>
						</tr>
					</tfoot>
				</table>
			</div>
		</section>

		<div class="bday-toolbar">
			<label v-if="sheet !== 'not_taken'" class="bday-sort">
				Show
				<select v-model="pick.show">
					<option value="all">All</option>
					<option value="pending">Action not taken</option>
					<option value="done">Action taken</option>
				</select>
			</label>
			<label v-if="data.columns.length > 1" class="bday-sort">
				Month
				<select v-model="pick.month">
					<option value="">All</option>
					<option v-for="m in data.columns" :key="m.key" :value="m.key">{{ m.month }} {{ m.year }}</option>
				</select>
			</label>
			<input v-model="pick.search" type="search" class="bday-search" placeholder="Search name, ID, parent, mobile…" aria-label="Search students" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<button v-if="pick.standard" type="button" class="bbr-btn secondary refr-expand" @click="pick.standard = ''">{{ stdLabel(pick.standard) }} ✕</button>
			<button v-if="pick.month" type="button" class="bbr-btn secondary refr-expand" @click="pick.month = ''">{{ monthLabel(pick.month) }} ✕</button>
			<button v-if="filtered" type="button" class="bbr-btn secondary refr-expand" @click="reset">Clear all</button>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "student" : "students" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list pm-list">
				<thead>
					<tr>
						<th class="c-num">#</th>
						<th>Month</th>
						<th>Student</th>
						<th>STD · Batch</th>
						<th>Mistakes (each category)</th>
						<th>Band</th>
						<th>Action not taken</th>
						<th class="c-parent">Parent · Mobile</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in shown" :key="`${r.student}|${r.month}`" :class="{ 'is-missed': r.missed && pending(r, cats).length }">
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-date">
							{{ r.month_label }}
							<small v-if="r.missed">Month over</small>
							<small v-else>This month</small>
						</td>
						<td class="c-name">
							<b :title="r.student_name">{{ cleanName(r.student_name) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student', r.student)" target="_blank" rel="noopener">{{ r.student }}</a>
								· {{ r.gender }}
							</small>
						</td>
						<td>{{ r.std_label }}<small v-if="r.batch">Batch {{ r.batch }}</small></td>
						<td class="c-why">
							{{ breakdown(r, cats) }}
							<small v-if="r.counts.attendance && (!cats.length || cats.includes('attendance'))">
								{{ r.absent }} Absent + {{ r.late }} Late
							</small>
							<small>
								<a v-if="r.mistakes" :href="recordLink(r)" target="_blank" rel="noopener">Mistake record</a>
								<template v-if="r.mistakes && meetingLink(r)"> · </template>
								<a v-if="meetingLink(r)" :href="meetingLink(r)" target="_blank" rel="noopener">Attendance meeting</a>
							</small>
						</td>
						<td>
							<b>{{ bandLabel(band(worst(r, cats).count)) }}</b>
							<small>{{ CATEGORY_LABEL[worst(r, cats).category] }} {{ worst(r, cats).count }}</small>
						</td>
						<td>
							<template v-if="pending(r, cats).length">
								<span v-for="a in pending(r, cats)" :key="a.label" class="pm-pill" :class="`is-${a.track}`">{{ a.label }}</span>
							</template>
							<span v-else>✓ All done</span>
						</td>
						<td class="c-parent">
							{{ r.father_name || r.mother_name || "–" }}
							<small v-if="r.mobile"><a :href="`tel:${r.mobile}`">{{ r.mobile }}</a></small>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-else class="bbr-state">{{ sheetRows.length ? "No students match these filters." : "No students on this sheet for this period." }}</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			Each category is counted <b>on its own</b> in the month: Test, Study and Behaviour from the Student Mistake
			Record, Attendance = Absent + Late days. 1 Attendance + 1 Behaviour + 1 Study is <b>not</b> 3. A student sits
			in the band of their highest selected category: <b>3+</b> = 3–4 (call home), <b>5+</b> = 5–9 (parents informed,
			parent meeting, photo), <b>10+</b> = 10 or more (also the category review). <b>Action not taken</b> lists every
			band with a step still not on file. Only Active students, under their standard and batch now.
		</p>
	</div>
</template>
