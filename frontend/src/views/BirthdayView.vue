<script setup lang="ts">
/** Admin: Student Birthday List -- today's birthdays, a month strip and photo cards. */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { BirthdayReport } from "@/api/types"
import BirthdayAvatar from "@/components/BirthdayAvatar.vue"
import BirthdayCard from "@/components/BirthdayCard.vue"
import {
	type BirthdaySort,
	type Quick,
	QUICK,
	SORTS,
	cleanName,
	dayMonth,
	groupStudents,
	matches,
	sortStudents,
	studentLink,
	whatsappLink,
	whenLabel,
	whenTone,
} from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num } from "@/lib/format"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { filters, setFilter, apiFilters, summary } = useFilters()
const data = ref<BirthdayReport | null>(null)
const error = ref("")
const loading = ref(false)
const quick = ref<Quick>("all")
const search = ref("")
const sort = ref<BirthdaySort>("upcoming")
/** List (default, one line per student) or compact cards; remembered on this device. */
const layout = ref<"list" | "cards">(localStorage.getItem("bbr-bday-layout") === "cards" ? "cards" : "list")
watch(layout, (v) => localStorage.setItem("bbr-bday-layout", v))
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<BirthdayReport>(props.report.key, sent.value, controller.signal)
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
const standardOrder = computed(() => options.data?.standards.map((s) => s.name) ?? [])
const todays = computed(() => sortStudents((data.value?.students ?? []).filter((s) => s.days_until === 0), "name"))
const next = computed(() => data.value?.students.find((s) => s.days_until > 0) ?? null)
const shown = computed(() =>
	sortStudents((data.value?.students ?? []).filter((s) => matches(s, quick.value, search.value)), sort.value, standardOrder.value),
)
const groups = computed(() => groupStudents(shown.value, sort.value))
const maxMonth = computed(() => Math.max(1, ...(data.value?.by_month ?? []).map((m) => m.count)))
const currentMonth = computed(() => (data.value ? Number(data.value.today.slice(5, 7)) : 0))

function pickMonth(month: string) {
	setFilter("month", filters.value.month === month ? "" : month)
}

function pickQuick(q: Quick) {
	quick.value = q
	// The quick ranges count from today across months: clear a month filter that would hide them.
	if (q !== "all" && filters.value.month) setFilter("month", "")
}

function exportCsv() {
	const d = data.value
	if (!d) return
	const rows: Cell[][] = [
		[d.title],
		[summary(props.report)],
		[`Generated ${date(d.generated_on)}`],
		[],
		["S.No", "Student ID", "Student Name", "Standard", "Batch", "Gender", "Date of Birth", "Birthday", "Turns", "When", "Father Name", "Mobile", "School"],
		...shown.value.map((s, i) => [
			i + 1, s.student, s.student_name, s.standard, s.batch, s.gender, date(s.date_of_birth), dayMonth(s.date_of_birth),
			s.turns, whenLabel(s), s.father_name, s.mobile, s.school,
		]),
	]
	downloadCsv(`${slug(props.report.nav)}_${slug(filters.value.month || "All_Months")}`, rows)
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content bday" :class="{ 'is-loading': loading }">
		<!-- today's birthdays: one compact strip -->
		<section class="bday-hero" :class="{ empty: !todays.length }" aria-label="Today's birthdays">
			<div class="bday-hero-head">
				<span class="bday-hero-title">
					<template v-if="todays.length">🎉 Happy Birthday! <small>{{ todays.length }} today · {{ date(data.today) }}</small></template>
					<template v-else>🎂 No birthdays today <small>{{ date(data.today) }}</small></template>
				</span>
				<span v-if="!todays.length && next" class="bday-hero-next">
					Next: <b>{{ cleanName(next.student_name) }}</b> ({{ next.standard }}) · {{ dayMonth(next.date_of_birth) }} ·
					{{ whenLabel(next) || `in ${next.days_until} days` }}
				</span>
			</div>
			<div v-if="todays.length" class="bday-today">
				<a
					v-for="s in todays"
					:key="s.student"
					class="bday-today-chip"
					:href="whatsappLink(s.whatsapp, s.student_name) || studentLink(tuitionUrl, s.student)"
					target="_blank"
					rel="noopener"
					:title="whatsappLink(s.whatsapp, s.student_name) ? 'Send wishes on WhatsApp' : 'Open student'"
				>
					<BirthdayAvatar :s="s" :size="36" />
					<span><b>{{ cleanName(s.student_name) }}</b><small>{{ s.standard }} · Turns {{ s.turns }}</small></span>
				</a>
			</div>
		</section>

		<!-- tiles -->
		<section class="bbr-tiles bday-tiles" aria-label="Summary">
			<button type="button" class="bbr-tile" :class="{ active: quick === 'today' }" @click="pickQuick('today')">
				<span class="bbr-tile-label">🎂 Today</span>
				<span class="bbr-tile-value">{{ num(data.summary.today) }}</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: quick === 'week' }" @click="pickQuick('week')">
				<span class="bbr-tile-label">Next 7 days</span>
				<span class="bbr-tile-value">{{ num(data.summary.next_7) }}</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: quick === 'next30' }" @click="pickQuick('next30')">
				<span class="bbr-tile-label">Next 30 days</span>
				<span class="bbr-tile-value">{{ num(data.summary.next_30) }}</span>
			</button>
			<button type="button" class="bbr-tile" @click="quick = 'all'; pickMonth(data.by_month[currentMonth - 1].month)">
				<span class="bbr-tile-label">This month</span>
				<span class="bbr-tile-value">{{ num(data.summary.this_month) }}</span>
				<span class="bbr-tile-sub">{{ data.by_month[currentMonth - 1]?.month }}</span>
			</button>
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Active students</span>
				<span class="bbr-tile-value">{{ num(data.summary.total) }}</span>
				<span class="bbr-tile-sub">{{ num(data.summary.with_photo) }} with photo</span>
			</div>
		</section>

		<!-- birthdays per month: click to filter -->
		<nav class="bday-months" aria-label="Birthdays per month">
			<button
				v-for="(m, i) in data.by_month"
				:key="m.month"
				type="button"
				:class="[`m-${m.label}`, { active: filters.month === m.month, current: i + 1 === currentMonth }]"
				:aria-pressed="filters.month === m.month"
				:title="`${m.count} birthdays in ${m.month}`"
				@click="pickMonth(m.month)"
			>
				<span class="bday-bar"><span :style="{ height: `${(100 * m.count) / maxMonth}%` }"></span></span>
				<span class="bday-month-count">{{ m.count }}</span>
				<span class="bday-month-label">{{ m.label }}</span>
			</button>
		</nav>

		<!-- list filters -->
		<div class="bday-toolbar">
			<div class="bday-chips" role="group" aria-label="Show">
				<button v-for="q in QUICK" :key="q.key" type="button" :class="{ active: quick === q.key }" @click="pickQuick(q.key)">
					{{ q.label }}
				</button>
			</div>
			<input v-model="search" type="search" class="bday-search" placeholder="Search name, ID, father, school…" aria-label="Search students" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<div class="bday-chips" role="group" aria-label="Layout">
				<button type="button" :class="{ active: layout === 'list' }" @click="layout = 'list'">☰ List</button>
				<button type="button" :class="{ active: layout === 'cards' }" @click="layout = 'cards'">▦ Cards</button>
			</div>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "student" : "students" }}</span>
		</div>

		<section v-for="g in groups" :key="g.key" class="bday-group">
			<h3 class="bday-group-title">{{ g.label }} <span>{{ g.students.length }}</span></h3>
			<div v-if="layout === 'cards'" class="bday-grid">
				<BirthdayCard v-for="s in g.students" :key="s.student" :s="s" :tuition-url="tuitionUrl" />
			</div>
			<div v-else class="bday-list-wrap">
				<table class="bday-list">
					<thead>
						<tr>
							<th class="c-photo"><span class="sr-only">Photo</span></th>
							<th>Student</th>
							<th>Standard</th>
							<th>Batch</th>
							<th>Birthday</th>
							<th>Turns</th>
							<th>When</th>
							<th>Father · Mobile</th>
							<th class="c-act"><span class="sr-only">Actions</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="s in g.students" :key="s.student" :class="whenTone(s) && `is-${whenTone(s)}`">
							<td class="c-photo"><BirthdayAvatar :s="s" :size="34" /></td>
							<td class="c-name">
								<b :title="s.student_name">{{ cleanName(s.student_name) }}</b>
								<small>{{ s.student }}</small>
							</td>
							<td>{{ s.standard }}</td>
							<td>{{ s.batch || "–" }}</td>
							<td class="c-day">{{ dayMonth(s.date_of_birth) }}</td>
							<td class="c-num">{{ s.turns }}</td>
							<td><span v-if="whenLabel(s)" class="bday-when">{{ whenLabel(s) }}</span></td>
							<td class="c-parent">{{ s.father_name || "–" }}<small v-if="s.mobile">{{ s.mobile }}</small></td>
							<td class="c-act">
								<a v-if="whatsappLink(s.whatsapp, s.student_name)" class="bday-wa" :href="whatsappLink(s.whatsapp, s.student_name)!" target="_blank" rel="noopener" title="Send birthday wishes on WhatsApp" aria-label="Send wishes on WhatsApp">💬</a>
								<a class="bday-open" :href="studentLink(tuitionUrl, s.student)" target="_blank" rel="noopener" :title="`Open ${s.student}`" aria-label="Open student record">↗</a>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</section>
		<div v-if="!shown.length" class="bbr-state">No birthdays match these filters.</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />
			Active students with a date of birth. <b>Month</b> is the birth month. <b>Turns</b> is the age on the next birthday;
			a 29 Feb birthday is shown on 28 Feb in other years. <b>Send wishes</b> opens WhatsApp with a greeting to the
			family's WhatsApp number.
		</p>
	</div>
</template>
