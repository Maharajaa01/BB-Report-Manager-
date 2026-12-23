<script setup lang="ts">
/** Admin: Re-Join Students Report -- every student who discontinued and rejoined, with full spell history and current status. */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { RejoinedReport } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num, rupees } from "@/lib/format"
import { docLink } from "@/lib/referrals"
import {
	type OutcomeFilter,
	type RejoinedPick,
	type RejoinedSort,
	NO_PICK,
	SORTS,
	gapLabel,
	matches,
	ordinal,
	outcomeClass,
	rejoinedCsv,
	sortRows,
} from "@/lib/rejoined"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { filters, apiFilters, summary } = useFilters()
const data = ref<RejoinedReport | null>(null)
const error = ref("")
const loading = ref(false)
const pick = ref<RejoinedPick>({ ...NO_PICK })
const sort = ref<RejoinedSort>("rejoin_desc")
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<RejoinedReport>(props.report.key, sent.value, controller.signal)
		const d = data.value
		const p = pick.value
		if (p.standard && !d.by_standard.some((s) => s.standard === p.standard)) p.standard = ""
		if (p.month && !d.by_month.some((m) => m.key === p.month)) p.month = ""
		if (p.reason && !d.by_reason.some((r) => r.label === p.reason)) p.reason = ""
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
		data.value?.standards ?? [],
	),
)
const activeMonths = computed(() => (data.value?.by_month ?? []).filter((m) => m.count > 0 || !filters.value.month))
const maxMonth = computed(() => Math.max(1, ...activeMonths.value.map((m) => m.count)))
const maxStd = computed(() => Math.max(1, ...(data.value?.by_standard ?? []).map((s) => s.rejoined)))
const maxReason = computed(() => Math.max(1, ...(data.value?.by_reason ?? []).map((r) => r.count)))
const monthLabel = (key: string) => {
	const m = data.value?.by_month.find((c) => c.key === key)
	return m ? `${m.month} ${m.year}` : key
}
const filtered = computed(() => {
	const p = pick.value
	return !!(p.outcome || p.standard || p.month || p.reason || p.search)
})

function toggleOutcome(o: OutcomeFilter) {
	pick.value.outcome = pick.value.outcome === o ? "" : o
}
function toggleStandard(s: string) {
	pick.value.standard = pick.value.standard === s ? "" : s
}
function toggleMonth(k: string) {
	pick.value.month = pick.value.month === k ? "" : k
}
function toggleReason(label: string) {
	pick.value.reason = pick.value.reason === label ? "" : label
}
const reset = () => (pick.value = { ...NO_PICK })

const pct = (n: number, d: number) => (d ? Math.round((100 * n) / d) : 0)

function exportCsv() {
	const d = data.value
	if (!d) return
	const head: Cell[][] = [
		[d.title],
		[`ACADEMIC YEAR : ${d.academic_year_label}`],
		[summary(props.report)],
		[`Generated ${date(d.generated_on)}`],
		[],
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(filters.value.academic_year)}`, [...head, ...rejoinedCsv(d, shown.value)])
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr rj" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title }}</h2>
			<span>Academic Year {{ data.academic_year_label }} · {{ data.period }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<button type="button" class="bbr-tile" :class="{ active: !pick.outcome }" @click="pick.outcome = ''">
				<span class="bbr-tile-label">Total rejoined</span>
				<span class="bbr-tile-value">{{ num(data.summary.total_rejoins) }}</span>
				<span class="bbr-tile-sub">{{ num(data.summary.unique_students) }} {{ data.summary.unique_students === 1 ? "student" : "students" }}</span>
			</button>
			<button type="button" class="bbr-tile rj-active" :class="{ active: pick.outcome === 'active' }" @click="toggleOutcome('active')">
				<span class="bbr-tile-label">Still active</span>
				<span class="bbr-tile-value">{{ num(data.summary.still_active) }}</span>
				<span class="bbr-tile-sub">{{ data.summary.retention_pct ?? 0 }}% retained after rejoin</span>
			</button>
			<button type="button" class="bbr-tile rj-disc" :class="{ active: pick.outcome === 'discontinued_again' }" @click="toggleOutcome('discontinued_again')">
				<span class="bbr-tile-label">Discontinued again</span>
				<span class="bbr-tile-value">{{ num(data.summary.discontinued_again) }}</span>
				<span class="bbr-tile-sub">{{ pct(data.summary.discontinued_again, data.summary.unique_students) }}% left again</span>
			</button>
			<button v-if="data.summary.suspended" type="button" class="bbr-tile warn" :class="{ active: pick.outcome === 'suspended' }" @click="toggleOutcome('suspended')">
				<span class="bbr-tile-label">Suspended</span>
				<span class="bbr-tile-value">{{ num(data.summary.suspended) }}</span>
				<span class="bbr-tile-sub">currently suspended</span>
			</button>
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Avg. gap away</span>
				<span class="bbr-tile-value">{{ data.summary.avg_gap_days !== null ? `${data.summary.avg_gap_days}d` : "–" }}</span>
				<span class="bbr-tile-sub">
					<template v-if="data.summary.max_gap_days !== null">longest {{ data.summary.max_gap_days }} days</template>
					<template v-else>discontinued to rejoined</template>
				</span>
			</div>
			<button v-if="data.summary.multi_rejoin_students" type="button" class="bbr-tile warn" :class="{ active: pick.outcome === 'multi' }" @click="toggleOutcome('multi')">
				<span class="bbr-tile-label">Rejoined 2+ times</span>
				<span class="bbr-tile-value">{{ num(data.summary.multi_rejoin_students) }}</span>
				<span class="bbr-tile-sub">repeat rejoiners</span>
			</button>
		</section>

		<div v-if="rows.length" class="rj-panels">
			<section v-if="data.by_standard.length" class="bday-list-wrap rj-panel" aria-label="Standard wise breakdown">
				<h3 class="rj-panel-title">Standard wise</h3>
				<table class="bday-list nj-std">
					<thead>
						<tr>
							<th>Standard</th>
							<th class="c-num">Rejoined</th>
							<th class="c-num">Active</th>
							<th class="c-num">Left again</th>
							<th class="c-num">Avg gap</th>
							<th class="c-bar">Retained</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="s in data.by_standard"
							:key="s.standard"
							:class="{ active: pick.standard === s.standard }"
							:title="`Show rejoined students of ${s.standard}`"
							@click="toggleStandard(s.standard)"
						>
							<td><b>{{ s.standard }}</b></td>
							<td class="c-num">{{ s.rejoined }}</td>
							<td class="c-num nj-j">{{ s.active }}</td>
							<td class="c-num nj-n">{{ s.discontinued_again || "–" }}</td>
							<td class="c-num">{{ s.avg_gap_days !== null ? `${s.avg_gap_days}d` : "–" }}</td>
							<td class="c-bar">
								<span class="nj-bar" :style="{ width: `${(100 * s.rejoined) / maxStd}%` }">
									<span class="nj-bar-j" :style="{ width: `${pct(s.active, s.students)}%` }"></span>
								</span>
								<small>{{ pct(s.active, s.students) }}%</small>
							</td>
						</tr>
					</tbody>
				</table>
			</section>

			<section v-if="data.by_reason.length" class="bday-list-wrap rj-panel" aria-label="Discontinue reasons before rejoin">
				<h3 class="rj-panel-title">Reason before rejoining</h3>
				<ul class="rj-reasons">
					<li
						v-for="r in data.by_reason"
						:key="r.label"
						:class="{ active: pick.reason === r.label }"
						:title="`Show students who left due to ${r.label}`"
						@click="toggleReason(r.label)"
					>
						<span class="rj-reason-label">{{ r.label }}</span>
						<span class="rj-reason-track">
							<span class="rj-reason-bar" :style="{ width: `${(100 * r.count) / maxReason}%` }"></span>
						</span>
						<span class="rj-reason-count">{{ r.count }}</span>
					</li>
				</ul>
			</section>
		</div>

		<section v-if="activeMonths.length > 1" class="bday-list-wrap rj-months-wrap" aria-label="Month wise rejoins">
			<h3 class="rj-panel-title">Month wise rejoins</h3>
			<div class="rj-months">
				<button
					v-for="m in activeMonths"
					:key="m.key"
					type="button"
					:class="{ active: pick.month === m.key, empty: !m.count }"
					:disabled="!m.count"
					:title="`${m.month} ${m.year}: ${m.count} rejoined (${m.active} active, ${m.discontinued_again} discontinued again)`"
					@click="toggleMonth(m.key)"
				>
					<span class="rj-month-bar">
						<span :style="{ height: m.count ? `${(100 * m.count) / maxMonth}%` : '0%' }"></span>
					</span>
					<span class="rj-month-count">{{ m.count || "–" }}</span>
					<span class="rj-month-label">{{ m.label }}</span>
				</button>
			</div>
		</section>

		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Current status">
				<button type="button" :class="{ active: !pick.outcome }" @click="pick.outcome = ''">All ({{ rows.length }})</button>
				<button type="button" :class="{ active: pick.outcome === 'active' }" @click="pick.outcome = 'active'">
					Still active ({{ data.summary.still_active }})
				</button>
				<button type="button" :class="{ active: pick.outcome === 'discontinued_again' }" @click="pick.outcome = 'discontinued_again'">
					Discontinued again ({{ data.summary.discontinued_again }})
				</button>
				<button v-if="data.summary.suspended" type="button" :class="{ active: pick.outcome === 'suspended' }" @click="pick.outcome = 'suspended'">
					Suspended ({{ data.summary.suspended }})
				</button>
			</div>
			<input v-model="pick.search" type="search" class="bday-search" placeholder="Search name, ID, reason, mobile, school, area…" aria-label="Search rejoined students" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<button v-if="pick.standard" type="button" class="bbr-btn secondary refr-expand" @click="pick.standard = ''">{{ pick.standard }} ✕</button>
			<button v-if="pick.month" type="button" class="bbr-btn secondary refr-expand" @click="pick.month = ''">{{ monthLabel(pick.month) }} ✕</button>
			<button v-if="pick.reason" type="button" class="bbr-btn secondary refr-expand" @click="pick.reason = ''">{{ pick.reason }} ✕</button>
			<button v-if="pick.outcome === 'multi'" type="button" class="bbr-btn secondary refr-expand" @click="pick.outcome = ''">2+ rejoins ✕</button>
			<button v-if="filtered" type="button" class="bbr-btn secondary refr-expand" @click="reset">Clear all</button>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "record" : "records" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list rj-list">
				<thead>
					<tr>
						<th class="c-num">#</th>
						<th>Student</th>
						<th>Std · Batch</th>
						<th>Admitted</th>
						<th>Discontinued</th>
						<th>Rejoined</th>
						<th class="c-num">Gap</th>
						<th class="rj-reason-col">Reason for discontinue</th>
						<th>Current status</th>
						<th class="c-parent">Father · Mobile</th>
						<th>School · Area</th>
						<th class="c-amt">Fee</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in shown" :key="r.rejoin_log" :class="outcomeClass(r)">
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-name">
							<b :title="r.student_name">{{ cleanName(r.student_name) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student', r.student)" target="_blank" rel="noopener">{{ r.student }}</a>
								· {{ r.gender }}
								<span v-if="r.total_rejoins > 1" class="refr-pill pd-repeat" :title="`${ordinal(r.rejoin_number)} of ${r.total_rejoins} rejoins`">
									{{ ordinal(r.rejoin_number) }} rejoin
								</span>
							</small>
							<small>
								<a :href="docLink(tuitionUrl, 'student-rejoin-log', r.rejoin_log)" target="_blank" rel="noopener">{{ r.rejoin_log }}</a>
							</small>
						</td>
						<td>
							{{ r.standard }}<small v-if="r.group">{{ r.group }}</small>
							<small v-if="r.batch">Batch {{ r.batch }}</small>
						</td>
						<td class="c-date">{{ date(r.admission_date) || "–" }}</td>
						<td class="c-date">{{ date(r.discontinued_date) || "–" }}</td>
						<td class="c-date">
							<b>{{ date(r.rejoined_date) || "–" }}</b>
							<small v-if="r.days_since_rejoin !== null">
								{{ r.days_since_rejoin === 0 ? "today" : `${r.days_since_rejoin} days ago` }}
							</small>
						</td>
						<td class="c-num">{{ gapLabel(r.gap_days) }}</td>
						<td class="rj-reason-col">
							<span class="rj-cat">{{ r.discontinue_reason_category }}</span>
							<small v-if="r.discontinued_reason" class="rj-remarks" :title="r.discontinued_reason">{{ r.discontinued_reason }}</small>
						</td>
						<td class="rj-outcome-col">
							<span class="refr-pill" :class="outcomeClass(r)">{{ r.outcome }}</span>
							<template v-if="r.discontinued_again">
								<small v-if="r.again_discontinued_date" class="rj-again-date">Left on {{ date(r.again_discontinued_date) }}</small>
								<small v-if="r.again_discontinue_reason_category || r.again_discontinued_reason" class="rj-remarks" :title="[r.again_discontinue_reason_category, r.again_discontinued_reason].filter(Boolean).join(' — ')">
									{{ [r.again_discontinue_reason_category, r.again_discontinued_reason].filter(Boolean).join(" · ") }}
								</small>
							</template>
						</td>
						<td class="c-parent">
							{{ r.father_name || "–" }}
							<small v-if="r.mobile"><a :href="`tel:${r.mobile}`">{{ r.mobile }}</a></small>
						</td>
						<td class="nj-school">
							<span :title="r.school || ''">{{ r.school || "–" }}</span>
							<small v-if="r.area">{{ r.area }}</small>
						</td>
						<td class="c-amt">
							{{ r.monthly_fee ? rupees(r.monthly_fee) : "–" }}
							<small v-if="r.scholarship">Scholarship</small>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-else class="bbr-state">{{ rows.length ? "No rejoined students match these filters." : "No students rejoined in this period." }}</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			Read from <b>Student Rejoin Log</b> records whose <b>Rejoined Date</b> falls in the selected period.
			<b>Gap</b> = days between Discontinued Date and Rejoined Date. <b>Discontinued again</b> means the student was
			later marked Discontinued after rejoining (the latest date and reason from the Student record are shown below the status).
			Click any summary tile, standard, month, or reason to filter the list.
		</p>
	</div>
</template>
