<script setup lang="ts">
/** Admin: Enquired - Not Joined -- total enquired vs joined, and every student who enquired but has not joined. */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { NotJoinedReport } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num } from "@/lib/format"
import { type NotJoinedSort, type Show, SHOW, SORTS, followUpDue, matches, sortRows, statusCounts } from "@/lib/notJoined"
import { docLink } from "@/lib/referrals"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { filters, apiFilters, summary } = useFilters()
const data = ref<NotJoinedReport | null>(null)
const error = ref("")
const loading = ref(false)
const status = ref("")
const show = ref<Show>("all")
const search = ref("")
const sort = ref<NotJoinedSort>("date_desc")
const stdFilter = ref("")
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<NotJoinedReport>(props.report.key, sent.value, controller.signal)
		if (stdFilter.value && !data.value.by_standard.some((s) => s.standard === stdFilter.value)) stdFilter.value = ""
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
const today = computed(() => data.value?.today ?? "")
const rows = computed(() => data.value?.rows ?? [])
const inStd = computed(() => (stdFilter.value ? rows.value.filter((r) => r.standard === stdFilter.value) : rows.value))
const shown = computed(() =>
	sortRows(
		inStd.value.filter((r) => matches(r, show.value, status.value, search.value, today.value)),
		sort.value,
		data.value?.standards ?? [],
	),
)
const statuses = computed(() => statusCounts(inStd.value, data.value?.statuses ?? []))
const due = computed(() => rows.value.filter((r) => followUpDue(r, today.value)).length)
const matched = computed(() => rows.value.filter((r) => r.matched_student).length)
const maxStd = computed(() => Math.max(1, ...(data.value?.by_standard ?? []).map((s) => s.enquired)))
const pct = (n: number, d: number) => (d ? Math.round((100 * n) / d) : 0)

function toggleShow(s: Show) {
	show.value = show.value === s ? "all" : s
}

function exportCsv() {
	const d = data.value
	if (!d) return
	const s = d.summary
	const out: Cell[][] = [
		[d.title],
		[`ACADEMIC YEAR : ${d.academic_year_label}`],
		[summary(props.report)],
		[`Generated ${date(d.generated_on)}`],
		[],
		["Total Enquired", "Joined", "Not Joined", "Conversion %"],
		[s.enquired, s.joined, s.not_joined, s.conversion ?? ""],
		[],
		["STANDARD WISE"],
		["Standard", "Enquired", "Joined", "Not Joined"],
		...d.by_standard.map((x) => [x.standard, x.enquired, x.joined, x.enquired - x.joined]),
		[],
		["NOT JOINED STUDENTS"],
		[
			"S.No", "Enquiry", "Enquiry Date", "Student Name", "Standard", "Group", "Gender", "Status", "Source",
			"Father Name", "Mobile", "School", "Area", "Calls", "Last Call", "Last Call Note", "Next Follow-up",
			"Remarks", "Mobile Matches Student", "Matched Student Name",
		],
		...shown.value.map((r, i) => [
			i + 1, r.enquiry, date(r.enquiry_date), r.applicant_name, r.standard, r.group, r.gender, r.status, r.source,
			r.father_name, r.mobile, r.school, r.area, r.calls, date(r.last_call_date), r.last_call_note,
			date(r.next_follow_up_date), r.remarks, r.matched_student, r.matched_student_name,
		]),
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(filters.value.academic_year)}`, out)
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr nj" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title }}</h2>
			<span>Academic Year {{ data.academic_year_label }}{{ filters.month ? ` · ${filters.month}` : "" }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Total enquired</span>
				<span class="bbr-tile-value">{{ num(data.summary.enquired) }}</span>
				<span class="bbr-tile-sub">enquiry forms</span>
			</div>
			<div class="bbr-tile static nj-joined">
				<span class="bbr-tile-label">Joined</span>
				<span class="bbr-tile-value">{{ num(data.summary.joined) }}</span>
				<span class="bbr-tile-sub">{{ data.summary.conversion ?? 0 }}% conversion</span>
			</div>
			<button type="button" class="bbr-tile nj-not" :class="{ active: show === 'all' && !status }" @click="show = 'all'; status = ''">
				<span class="bbr-tile-label">Not joined</span>
				<span class="bbr-tile-value">{{ num(data.summary.not_joined) }}</span>
				<span class="bbr-tile-sub">{{ pct(data.summary.not_joined, data.summary.enquired) }}% of enquiries</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: show === 'follow_up_due' }" @click="toggleShow('follow_up_due')">
				<span class="bbr-tile-label">Follow-up due</span>
				<span class="bbr-tile-value">{{ num(due) }}</span>
				<span class="bbr-tile-sub">follow-up date reached</span>
			</button>
			<button v-if="matched" type="button" class="bbr-tile warn" :class="{ active: show === 'possible_joined' }" @click="toggleShow('possible_joined')">
				<span class="bbr-tile-label">Mobile matches a student</span>
				<span class="bbr-tile-value">{{ num(matched) }}</span>
				<span class="bbr-tile-sub">may have joined, not marked Converted</span>
			</button>
		</section>

		<div v-if="data.by_standard.length" class="bday-list-wrap nj-std-wrap">
			<table class="bday-list nj-std">
				<thead>
					<tr>
						<th>Standard</th>
						<th class="c-num">Enquired</th>
						<th class="c-num">Joined</th>
						<th class="c-num">Not joined</th>
						<th class="c-bar">Joined vs not joined</th>
					</tr>
				</thead>
				<tbody>
					<tr
						v-for="s in data.by_standard"
						:key="s.standard"
						:class="{ active: stdFilter === s.standard }"
						:title="`Show the not-joined students of ${s.standard}`"
						@click="stdFilter = stdFilter === s.standard ? '' : s.standard"
					>
						<td><b>{{ s.standard }}</b></td>
						<td class="c-num">{{ s.enquired }}</td>
						<td class="c-num nj-j">{{ s.joined }}</td>
						<td class="c-num nj-n">{{ s.enquired - s.joined }}</td>
						<td class="c-bar">
							<span class="nj-bar" :style="{ width: `${(100 * s.enquired) / maxStd}%` }">
								<span class="nj-bar-j" :style="{ width: `${pct(s.joined, s.enquired)}%` }"></span>
							</span>
							<small>{{ pct(s.joined, s.enquired) }}% joined</small>
						</td>
					</tr>
				</tbody>
				<tfoot>
					<tr>
						<td>Total</td>
						<td class="c-num">{{ data.summary.enquired }}</td>
						<td class="c-num">{{ data.summary.joined }}</td>
						<td class="c-num">{{ data.summary.not_joined }}</td>
						<td class="c-bar"><small>{{ data.summary.conversion ?? 0 }}% joined</small></td>
					</tr>
				</tfoot>
			</table>
		</div>

		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Enquiry status">
				<button type="button" :class="{ active: !status }" @click="status = ''">All ({{ inStd.length }})</button>
				<button v-for="s in statuses" :key="s.status" type="button" :class="{ active: status === s.status }" @click="status = s.status">
					{{ s.status }} ({{ s.count }})
				</button>
			</div>
			<label class="bday-sort">
				Show
				<select v-model="show">
					<option v-for="s in SHOW" :key="s.key" :value="s.key" :title="s.hint">{{ s.label }}</option>
				</select>
			</label>
			<input v-model="search" type="search" class="bday-search" placeholder="Search name, mobile, school, area…" aria-label="Search enquiries" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<button v-if="stdFilter" type="button" class="bbr-btn secondary refr-expand" @click="stdFilter = ''">{{ stdFilter }} ✕</button>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "student" : "students" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list nj-list">
				<thead>
					<tr>
						<th class="c-num">#</th>
						<th>Student</th>
						<th>Enquired on</th>
						<th>Standard</th>
						<th>Status</th>
						<th class="c-parent">Father · Mobile</th>
						<th>School · Area</th>
						<th>Last call</th>
						<th>Next follow-up</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in shown" :key="r.enquiry">
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-name">
							<b :title="r.applicant_name || ''">{{ cleanName(r.applicant_name || r.enquiry) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student-enquiry-form', r.enquiry)" target="_blank" rel="noopener">{{ r.enquiry }}</a>
								· {{ r.gender }}<template v-if="r.source"> · {{ r.source }}</template>
							</small>
							<small
								v-if="r.matched_student"
								class="nj-match"
								:class="{ strong: r.matched_same_name }"
								:title="r.matched_same_name ? 'Same name and mobile as this student: probably joined, mark the enquiry Converted' : 'Same mobile number as this student (sibling?)'"
							>
								{{ r.matched_same_name ? "Joined as" : "Mobile of" }}
								<a :href="docLink(tuitionUrl, 'student', r.matched_student)" target="_blank" rel="noopener">{{ cleanName(r.matched_student_name || r.matched_student) }}</a>
								<template v-if="r.matched_standard"> ({{ r.matched_standard }})</template>
							</small>
						</td>
						<td>
							{{ date(r.enquiry_date) }}
							<small v-if="r.days_since !== null">{{ r.days_since }} days ago</small>
						</td>
						<td>{{ r.standard }}<small v-if="r.group">{{ r.group }}</small></td>
						<td><span class="refr-pill" :class="`nj-${r.status.toLowerCase().replace(/[^a-z]/g, '')}`">{{ r.status }}</span></td>
						<td class="c-parent">
							{{ r.father_name || "–" }}
							<small v-if="r.mobile"><a :href="`tel:${r.mobile}`">{{ r.mobile }}</a></small>
						</td>
						<td class="nj-school">
							<span :title="r.school || ''">{{ r.school || "–" }}</span>
							<small v-if="r.area">{{ r.area }}</small>
						</td>
						<td class="nj-call">
							<template v-if="r.calls">
								{{ date(r.last_call_date) || "–" }} <small class="nj-calls">{{ r.calls }} {{ r.calls === 1 ? "call" : "calls" }}</small>
								<small v-if="r.last_call_note" :title="r.last_call_note">{{ r.last_call_note }}</small>
							</template>
							<i v-else class="refr-muted">Never called</i>
						</td>
						<td :class="{ 'nj-due': followUpDue(r, today) }">{{ date(r.next_follow_up_date) || "–" }}</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-else class="bbr-state">{{ data.summary.enquired ? "No not-joined students match these filters." : "No enquiries match these filters." }}</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			<b>Total enquired</b> = Student Enquiry Forms dated in the period (the same count as the Total Enquiry Report).
			<b>Joined</b> = enquiry marked Converted, or with a submitted Admission Form. <b>Not joined</b> = every other
			enquiry (Open, Follow-up, Lost). <b>Mobile matches a student</b>: the enquiry's mobile number belongs to an
			existing student — “Joined as” when the name matches too (the enquiry probably needs marking Converted),
			“Mobile of” otherwise (often a sibling). Click a standard to list only its students.
		</p>
	</div>
</template>
