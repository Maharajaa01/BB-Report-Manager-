<script setup lang="ts">
/**
 * TL: Promote & Demote Students -- every submitted Student Batch Transition, counted STD x month,
 * by batch move (II -> I), and listed student by student with the reason.
 */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { PromotionCounts, PromotionReport, PromotionStatus } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num } from "@/lib/format"
import { type PromotionPick, type PromotionSort, NO_PICK, SORTS, matches, moveKey, net, promotionsCsv, sortRows, statusLabel } from "@/lib/promotions"
import { docLink } from "@/lib/referrals"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { apiFilters, summary } = useFilters()
const data = ref<PromotionReport | null>(null)
const error = ref("")
const loading = ref(false)
const pick = ref<PromotionPick>({ ...NO_PICK })
const sort = ref<PromotionSort>("date_desc")
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<PromotionReport>(props.report.key, sent.value, controller.signal)
		// Keep only the picks the new data can still show.
		const d = data.value
		const p = pick.value
		if (p.standard && !d.standards.some((s) => s.key === p.standard)) p.standard = ""
		if (p.month && !d.columns.some((m) => m.key === p.month)) p.month = ""
		if (p.move && !d.batch_moves.some((m) => moveKey(m.from, m.to) === p.move)) p.move = ""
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
const repeaters = computed(() => new Set(rows.value.filter((r) => r.moves > 1).map((r) => r.student)).size)
/** Months to draw: the elapsed ones, or every month when a single one is picked. */
const months = computed(() => (data.value?.columns ?? []).filter((m) => data.value?.totals.values[m.key] !== null))
const monthLabel = (key: string) => {
	const m = data.value?.columns.find((c) => c.key === key)
	return m ? `${m.month} ${m.year}` : key
}
const stdLabel = (key: string) => data.value?.standards.find((s) => s.key === key)?.label ?? key
const filtered = computed(() => {
	const p = pick.value
	return !!(p.status || p.standard || p.month || p.repeat || p.move || p.search)
})

function setStatus(s: PromotionStatus | "") {
	pick.value.status = pick.value.status === s ? "" : s
}
function pickCell(standard: string, month: string) {
	const p = pick.value
	const same = p.standard === standard && p.month === month
	p.standard = same ? "" : standard
	p.month = same ? "" : month
}
function pickMove(from: string, to: string) {
	const k = moveKey(from, to)
	pick.value.move = pick.value.move === k ? "" : k
}
const reset = () => (pick.value = { ...NO_PICK })

const cellActive = (standard: string, month: string) => pick.value.standard === standard && pick.value.month === month
const empty = (c: PromotionCounts | null | undefined) => !c || (!c.promoted && !c.demoted)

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
		["Promoted", "Demoted", "Net", "Students moved"],
		[d.totals.promoted, d.totals.demoted, net(d.totals), d.totals.students],
		[],
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(d.period)}`, [...head, ...promotionsCsv(d, shown.value)])
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr pd" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title.toUpperCase() }}</h2>
			<span>{{ data.subtitle }} · Academic Year {{ data.academic_year_label }} · {{ data.period }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<button type="button" class="bbr-tile pd-up" :class="{ active: pick.status === 'Promotion' }" @click="setStatus('Promotion')">
				<span class="bbr-tile-label">Promoted</span>
				<span class="bbr-tile-value">▲ {{ num(data.totals.promoted) }}</span>
				<span class="bbr-tile-sub">moved to a better batch</span>
			</button>
			<button type="button" class="bbr-tile pd-down" :class="{ active: pick.status === 'Demote' }" @click="setStatus('Demote')">
				<span class="bbr-tile-label">Demoted</span>
				<span class="bbr-tile-value">▼ {{ num(data.totals.demoted) }}</span>
				<span class="bbr-tile-sub">moved to a lower batch</span>
			</button>
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Net</span>
				<span class="bbr-tile-value" :class="data.totals.promoted >= data.totals.demoted ? 'pd-pos' : 'pd-neg'">{{ net(data.totals) }}</span>
				<span class="bbr-tile-sub">promoted − demoted</span>
			</div>
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Students moved</span>
				<span class="bbr-tile-value">{{ num(data.totals.students) }}</span>
				<span class="bbr-tile-sub">{{ num(data.totals.promoted + data.totals.demoted) }} batch changes</span>
			</div>
			<button v-if="repeaters" type="button" class="bbr-tile warn" :class="{ active: pick.repeat }" @click="pick.repeat = !pick.repeat">
				<span class="bbr-tile-label">Moved more than once</span>
				<span class="bbr-tile-value">{{ num(repeaters) }}</span>
				<span class="bbr-tile-sub">students, in this period</span>
			</button>
		</section>

		<section class="bbr-sheet pd-sheet" :style="{ '--chart-bg': report.bg }">
			<p class="bbr-sheet-year">{{ data.subtitle }}</p>
			<h1 class="bbr-sheet-title">{{ data.title }} - STD &amp; Month Wise</h1>
			<div class="pd-grid-wrap">
				<table class="pd-grid">
					<thead>
						<tr>
							<th rowspan="2" class="c-std">STD</th>
							<th v-for="m in months" :key="m.key" class="c-month">{{ m.label }}</th>
							<th colspan="3" class="c-total">Total</th>
						</tr>
						<tr>
							<th v-for="m in months" :key="m.key" class="c-sub"><span class="pd-u">▲</span> <span class="pd-d">▼</span></th>
							<th class="c-sub pd-u">▲</th>
							<th class="c-sub pd-d">▼</th>
							<th class="c-sub">Net</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="s in data.standards" :key="s.key" :class="{ active: pick.standard === s.key && !pick.month }">
							<th class="c-std">
								<button type="button" :title="`Show the moves of ${s.label}`" @click="pickCell(s.key, '')">{{ s.label }}</button>
							</th>
							<td v-for="m in months" :key="m.key" class="c-cell" :class="{ active: cellActive(s.key, m.key), zero: empty(s.values[m.key]) }">
								<button
									v-if="!empty(s.values[m.key])"
									type="button"
									:title="`${s.label} · ${monthLabel(m.key)}: ${s.values[m.key]!.promoted} promoted, ${s.values[m.key]!.demoted} demoted`"
									@click="pickCell(s.key, m.key)"
								>
									<span class="pd-u" :class="{ nil: !s.values[m.key]!.promoted }">{{ s.values[m.key]!.promoted }}</span>
									<span class="pd-d" :class="{ nil: !s.values[m.key]!.demoted }">{{ s.values[m.key]!.demoted }}</span>
								</button>
								<span v-else class="pd-dash">–</span>
							</td>
							<td class="c-tot pd-u">{{ s.promoted || "–" }}</td>
							<td class="c-tot pd-d">{{ s.demoted || "–" }}</td>
							<td class="c-tot" :class="s.promoted - s.demoted > 0 ? 'pd-pos' : s.promoted - s.demoted < 0 ? 'pd-neg' : ''">
								{{ s.promoted || s.demoted ? net(s) : "–" }}
							</td>
						</tr>
					</tbody>
					<tfoot>
						<tr>
							<th class="c-std">TOTAL</th>
							<td v-for="m in months" :key="m.key" class="c-cell" :class="{ active: cellActive('', m.key), zero: empty(data.totals.values[m.key]) }">
								<button v-if="!empty(data.totals.values[m.key])" type="button" :title="`Show the moves of ${monthLabel(m.key)}`" @click="pickCell('', m.key)">
									<span class="pd-u">{{ data.totals.values[m.key]!.promoted }}</span>
									<span class="pd-d">{{ data.totals.values[m.key]!.demoted }}</span>
								</button>
								<span v-else class="pd-dash">–</span>
							</td>
							<td class="c-tot pd-u">{{ data.totals.promoted }}</td>
							<td class="c-tot pd-d">{{ data.totals.demoted }}</td>
							<td class="c-tot" :class="data.totals.promoted >= data.totals.demoted ? 'pd-pos' : 'pd-neg'">{{ net(data.totals) }}</td>
						</tr>
					</tfoot>
				</table>
			</div>
		</section>

		<section v-if="data.batch_moves.length" class="pd-moves" aria-label="Batch moves">
			<h3>Batch moves</h3>
			<div class="pd-move-list">
				<button
					v-for="m in data.batch_moves"
					:key="moveKey(m.from, m.to)"
					type="button"
					class="pd-move"
					:class="[m.status === 'Promotion' ? 'up' : 'down', { active: pick.move === moveKey(m.from, m.to) }]"
					@click="pickMove(m.from, m.to)"
				>
					<span class="pd-move-path">{{ m.from }} <span aria-hidden="true">→</span> {{ m.to }}</span>
					<b>{{ m.count }}</b>
				</button>
			</div>
		</section>

		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Status">
				<button type="button" :class="{ active: !pick.status }" @click="pick.status = ''">All</button>
				<button type="button" :class="{ active: pick.status === 'Promotion' }" @click="pick.status = 'Promotion'">▲ Promoted</button>
				<button type="button" :class="{ active: pick.status === 'Demote' }" @click="pick.status = 'Demote'">▼ Demoted</button>
			</div>
			<input v-model="pick.search" type="search" class="bday-search" placeholder="Search name, ID, reason, mobile…" aria-label="Search students" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<button v-if="pick.standard" type="button" class="bbr-btn secondary refr-expand" @click="pick.standard = ''">{{ stdLabel(pick.standard) }} ✕</button>
			<button v-if="pick.month" type="button" class="bbr-btn secondary refr-expand" @click="pick.month = ''">{{ monthLabel(pick.month) }} ✕</button>
			<button v-if="pick.move" type="button" class="bbr-btn secondary refr-expand" @click="pick.move = ''">{{ pick.move.replace(">", " → ") }} ✕</button>
			<button v-if="pick.repeat" type="button" class="bbr-btn secondary refr-expand" @click="pick.repeat = false">Moved 2+ times ✕</button>
			<button v-if="filtered" type="button" class="bbr-btn secondary refr-expand" @click="reset">Clear all</button>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "move" : "moves" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list pd-list">
				<thead>
					<tr>
						<th class="c-num">#</th>
						<th>Date</th>
						<th>Student</th>
						<th>STD</th>
						<th>Batch move</th>
						<th class="c-reason">Reason</th>
						<th>Batch now</th>
						<th class="c-parent">Father · Mobile</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in shown" :key="r.transition" :class="r.status === 'Promotion' ? 'is-up' : 'is-down'">
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-date">
							{{ date(r.effective_date) }}
							<small>{{ r.days_ago === 0 ? "today" : `${r.days_ago} days ago` }}</small>
						</td>
						<td class="c-name">
							<b :title="r.student_name">{{ cleanName(r.student_name) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student', r.student)" target="_blank" rel="noopener">{{ r.student }}</a>
								· {{ r.gender }}
								<span v-if="r.moves > 1" class="refr-pill pd-repeat" :title="`${r.moves} batch changes in this period`">{{ r.moves }}× moved</span>
							</small>
						</td>
						<td>{{ r.std_label }}</td>
						<td class="c-move">
							<a :href="docLink(tuitionUrl, 'student-batch-transition', String(r.transition))" target="_blank" rel="noopener" class="pd-pill" :title="statusLabel(r.status)">
								<span aria-hidden="true">{{ r.status === "Promotion" ? "▲" : "▼" }}</span>
								{{ r.previous_batch }} → {{ r.new_batch }}
							</a>
							<small>{{ statusLabel(r.status) }}<template v-if="r.steps && r.steps > 1"> · {{ r.steps }} batches</template></small>
						</td>
						<td class="c-reason"><span :title="r.reason">{{ r.reason || "–" }}</span></td>
						<td>
							{{ r.current_batch || "–" }}
							<small v-if="r.student_status && r.student_status !== 'Active'" class="pd-left">{{ r.student_status }}</small>
						</td>
						<td class="c-parent">
							{{ r.father_name || "–" }}
							<small v-if="r.mobile"><a :href="`tel:${r.mobile}`">{{ r.mobile }}</a></small>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-else class="bbr-state">{{ rows.length ? "No moves match these filters." : "No students were promoted or demoted in this period." }}</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			Counted from submitted <b>Student Batch Transitions</b> by their effective date. <b>Promoted</b> = moved to a
			better batch ({{ data.batches.join(" → ") }} is best to lowest), <b>Demoted</b> = moved to a lower one. A move counts
			under the standard the student was in when moved; the Batch filter matches the batch moved from or to.
			Click a cell, a standard or a batch move to list only those students.
			<template v-if="data.drafts">
				<br />{{ data.drafts }} {{ data.drafts === 1 ? "transition is" : "transitions are" }} still a draft: not counted
				until submitted, as the student has not been moved yet.
			</template>
		</p>
	</div>
</template>
