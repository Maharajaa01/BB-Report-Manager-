<script setup lang="ts">
/**
 * TL Call Works: Parent Meeting Not Done -- every student-month where the parents were called in
 * (5+ mistakes in a category, or 5+ Absent / Late days) and the meeting is not yet on file.
 * Counted STD x month, then listed student by student with whom to call.
 */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { MeetingCounts, MeetingKind, MeetingReport, MeetingRow } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num } from "@/lib/format"
import { type MeetingPick, type MeetingSort, KIND_LABEL, NO_PICK, SHOW, SORTS, matches, meetingsCsv, reason, sortRows, stage } from "@/lib/meetings"
import { docLink } from "@/lib/referrals"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { apiFilters, summary } = useFilters()
const data = ref<MeetingReport | null>(null)
const error = ref("")
const loading = ref(false)
const pick = ref<MeetingPick>({ ...NO_PICK })
const sort = ref<MeetingSort>("month_desc")
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<MeetingReport>(props.report.key, sent.value, controller.signal)
		const d = data.value
		const p = pick.value
		if (p.standard && !d.standards.some((s) => s.key === p.standard)) p.standard = ""
		if (p.month && !d.columns.some((m) => m.key === p.month)) p.month = ""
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
const rows = computed(() => data.value?.rows ?? [])
const shown = computed(() =>
	sortRows(
		rows.value.filter((r) => matches(r, pick.value)),
		sort.value,
		(data.value?.standards ?? []).map((s) => s.key),
	),
)
/** Months to draw: the elapsed ones. */
const months = computed(() => (data.value?.columns ?? []).filter((m) => data.value?.totals.values[m.key] !== null))
const monthLabel = (key: string) => {
	const m = data.value?.columns.find((c) => c.key === key)
	return m ? `${m.month} ${m.year}` : key
}
const stdLabel = (key: string) => data.value?.standards.find((s) => s.key === key)?.label ?? key
const filtered = computed(() => {
	const p = pick.value
	return !!(p.kind || p.show !== "all" || p.standard || p.month || p.search)
})
const informedCount = computed(() => rows.value.filter((r) => r.informed).length)

function setKind(k: MeetingKind | "") {
	pick.value.kind = pick.value.kind === k ? "" : k
}
function toggleShow(s: MeetingPick["show"]) {
	pick.value.show = pick.value.show === s ? "all" : s
}
function pickCell(standard: string, month: string) {
	const p = pick.value
	const same = p.standard === standard && p.month === month
	p.standard = same ? "" : standard
	p.month = same ? "" : month
}
const reset = () => (pick.value = { ...NO_PICK })
const cellActive = (standard: string, month: string) => pick.value.standard === standard && pick.value.month === month
const empty = (c: MeetingCounts | null | undefined) => !c || !c.total

const recordLink = (r: MeetingRow) =>
	r.record ? docLink(tuitionUrl.value, r.kind === "mistakes" ? "student-mistake-record" : "attendance-parent-meeting", r.record) : ""

function exportCsv() {
	const d = data.value
	if (!d) return
	const head: Cell[][] = [
		[d.subtitle],
		[d.title.toUpperCase()],
		[`ACADEMIC YEAR : ${d.academic_year_label}`],
		[summary(props.report)],
		[`Generated ${date(d.generated_on)}`],
		[],
		["Meetings Not Done", "Mistakes", "Absent / Late", "Students", "Parents Not Informed", "Missed (month over)"],
		[d.totals.total, d.totals.mistakes, d.totals.attendance, d.totals.students, d.totals.not_informed, d.totals.missed],
		[],
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(d.period)}`, [...head, ...meetingsCsv(d, shown.value)])
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr pm" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title.toUpperCase() }}</h2>
			<span>{{ data.subtitle }} · Academic Year {{ data.academic_year_label }} · {{ data.period }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<button type="button" class="bbr-tile pm-all" :class="{ active: !filtered }" @click="reset">
				<span class="bbr-tile-label">Meetings not done</span>
				<span class="bbr-tile-value">{{ num(data.totals.total) }}</span>
				<span class="bbr-tile-sub">{{ num(data.totals.students) }} students</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: pick.kind === 'mistakes' }" @click="setKind('mistakes')">
				<span class="bbr-tile-label">Mistakes</span>
				<span class="bbr-tile-value">{{ num(data.totals.mistakes) }}</span>
				<span class="bbr-tile-sub">{{ data.threshold }}+ in Test / Study / Behaviour</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: pick.kind === 'attendance' }" @click="setKind('attendance')">
				<span class="bbr-tile-label">Absent / Late</span>
				<span class="bbr-tile-value">{{ num(data.totals.attendance) }}</span>
				<span class="bbr-tile-sub">{{ data.threshold }}+ days in a month</span>
			</button>
			<button type="button" class="bbr-tile warn" :class="{ active: pick.show === 'not_informed' }" @click="toggleShow('not_informed')">
				<span class="bbr-tile-label">Parents not informed</span>
				<span class="bbr-tile-value">{{ num(data.totals.not_informed) }}</span>
				<span class="bbr-tile-sub">call them first</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: pick.show === 'informed' }" @click="toggleShow('informed')">
				<span class="bbr-tile-label">Informed, not come</span>
				<span class="bbr-tile-value">{{ num(informedCount) }}</span>
				<span class="bbr-tile-sub">follow up the parents</span>
			</button>
			<button v-if="data.totals.missed" type="button" class="bbr-tile pm-missed" :class="{ active: pick.show === 'missed' }" @click="toggleShow('missed')">
				<span class="bbr-tile-label">Missed</span>
				<span class="bbr-tile-value">{{ num(data.totals.missed) }}</span>
				<span class="bbr-tile-sub">month over, no meeting</span>
			</button>
		</section>

		<section class="bbr-sheet pd-sheet" :style="{ '--chart-bg': report.bg }">
			<p class="bbr-sheet-year">{{ data.subtitle }}</p>
			<h1 class="bbr-sheet-title">{{ data.title }} - STD &amp; Month Wise</h1>
			<div class="pd-grid-wrap">
				<table class="pd-grid">
					<thead>
						<tr>
							<th class="c-std">STD</th>
							<th v-for="m in months" :key="m.key" class="c-month">{{ m.label }}</th>
							<th class="c-total" title="Mistakes">Mist.</th>
							<th class="c-total" title="Absent / Late">Att.</th>
							<th class="c-total">Total</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="s in data.standards" :key="s.key" :class="{ active: pick.standard === s.key && !pick.month }">
							<th class="c-std">
								<button type="button" :title="`Show the meetings of ${s.label}`" @click="pickCell(s.key, '')">{{ s.label }}</button>
							</th>
							<td v-for="m in months" :key="m.key" class="c-cell" :class="{ active: cellActive(s.key, m.key), zero: empty(s.values[m.key]) }">
								<button
									v-if="!empty(s.values[m.key])"
									type="button"
									:title="`${s.label} · ${monthLabel(m.key)}: ${s.values[m.key]!.mistakes} mistakes, ${s.values[m.key]!.attendance} absent / late`"
									@click="pickCell(s.key, m.key)"
								>
									{{ s.values[m.key]!.total }}
								</button>
								<span v-else class="pd-dash">–</span>
							</td>
							<td class="c-tot">{{ s.mistakes || "–" }}</td>
							<td class="c-tot">{{ s.attendance || "–" }}</td>
							<td class="c-tot pm-red">{{ s.total || "–" }}</td>
						</tr>
					</tbody>
					<tfoot>
						<tr>
							<th class="c-std">TOTAL</th>
							<td v-for="m in months" :key="m.key" class="c-cell" :class="{ active: cellActive('', m.key), zero: empty(data.totals.values[m.key]) }">
								<button v-if="!empty(data.totals.values[m.key])" type="button" :title="`Show the meetings of ${monthLabel(m.key)}`" @click="pickCell('', m.key)">
									{{ data.totals.values[m.key]!.total }}
								</button>
								<span v-else class="pd-dash">–</span>
							</td>
							<td class="c-tot">{{ data.totals.mistakes }}</td>
							<td class="c-tot">{{ data.totals.attendance }}</td>
							<td class="c-tot pm-red">{{ data.totals.total }}</td>
						</tr>
					</tfoot>
				</table>
			</div>
		</section>

		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Reason">
				<button type="button" :class="{ active: !pick.kind }" @click="pick.kind = ''">All</button>
				<button type="button" :class="{ active: pick.kind === 'mistakes' }" @click="pick.kind = 'mistakes'">Mistakes</button>
				<button type="button" :class="{ active: pick.kind === 'attendance' }" @click="pick.kind = 'attendance'">Absent / Late</button>
			</div>
			<label class="bday-sort">
				Show
				<select v-model="pick.show">
					<option v-for="s in SHOW" :key="s.key" :value="s.key" :title="s.hint">{{ s.label }}</option>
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
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "meeting" : "meetings" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list pm-list">
				<thead>
					<tr>
						<th class="c-num">#</th>
						<th>Month</th>
						<th>Student</th>
						<th>STD · Batch</th>
						<th>Why called in</th>
						<th>Parents informed</th>
						<th>Next step</th>
						<th class="c-parent">Parent · Mobile</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in shown" :key="`${r.kind}|${r.student}|${r.month}`" :class="{ 'is-missed': r.missed, 'is-uninformed': !r.informed }">
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-date">
							{{ r.month_label }}
							<small v-if="r.missed" class="pm-missed-tag">Missed</small>
							<small v-else>This month</small>
						</td>
						<td class="c-name">
							<b :title="r.student_name">{{ cleanName(r.student_name) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student', r.student)" target="_blank" rel="noopener">{{ r.student }}</a>
								· {{ r.gender }}
								<span v-if="r.meetings > 1" class="refr-pill pd-repeat" :title="`${r.meetings} meetings not done in this period`">{{ r.meetings }}× due</span>
							</small>
						</td>
						<td>{{ r.std_label }}<small v-if="r.batch">Batch {{ r.batch }}</small></td>
						<td class="c-why">
							<a v-if="r.record" :href="recordLink(r)" target="_blank" rel="noopener" class="pm-pill" :class="`is-${r.kind}`">{{ KIND_LABEL[r.kind] }}</a>
							<span v-else class="pm-pill" :class="`is-${r.kind}`" title="No Attendance Parent Meeting opened yet">{{ KIND_LABEL[r.kind] }}</span>
							<small>{{ reason(r) }}</small>
							<small v-if="r.call_done === false" class="pm-warn">Call home not made either</small>
						</td>
						<td>
							<template v-if="r.informed">
								✓ {{ date(r.informed_on) || "Yes" }}
								<small v-if="r.days_waiting !== null">{{ r.days_waiting === 0 ? "today" : `${r.days_waiting} days ago` }}</small>
							</template>
							<b v-else class="pm-warn">Not informed</b>
						</td>
						<td>{{ stage(r) }}</td>
						<td class="c-parent">
							{{ r.father_name || r.mother_name || "–" }}
							<small v-if="r.mobile"><a :href="`tel:${r.mobile}`">{{ r.mobile }}</a></small>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-else class="bbr-state">{{ rows.length ? "No meetings match these filters." : "Every parent meeting due in this period is done." }}</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			A parent meeting is due when, in one month, a student reaches <b>{{ data.threshold }} mistakes</b> in Test, Study or
			Behaviour (Student Mistake Record) or <b>{{ data.threshold }} Absent / Late days</b> (Attendance Parent Meeting).
			It is listed here until the staff tick <b>Parents Met the Staff</b>. <b>Missed</b> = the month ended without the
			meeting. Only Active students are counted, under their standard and batch now. Click a cell or a standard to list
			only those students.
		</p>
	</div>
</template>
