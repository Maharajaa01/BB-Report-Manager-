<script setup lang="ts">
/** Admin: Student Referral Report -- per referrer: who they referred, amount earned / used / available / expired. */
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { ReferralReport, Referrer } from "@/api/types"
import { cleanName } from "@/lib/birthdays"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date, num, rupees } from "@/lib/format"
import {
	type ReferralSort,
	type Show,
	SHOW,
	SORTS,
	STATUS,
	docLink,
	inPeriod,
	matches,
	periodLabel,
	periods,
	sortReferrers,
	totals,
} from "@/lib/referrals"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { apiFilters, summary } = useFilters()
const data = ref<ReferralReport | null>(null)
const error = ref("")
const loading = ref(false)
const period = ref("")
const show = ref<Show>("all")
const search = ref("")
const sort = ref<ReferralSort>("referrals")
const open = ref(new Set<string>())
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<ReferralReport>(props.report.key, sent.value, controller.signal)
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
const periodList = computed(() => periods(data.value?.referrers ?? []))
/** Referrers in the chosen period: the tiles count these. */
const scoped = computed(() => inPeriod(data.value?.referrers ?? [], period.value))
const all = computed(() => totals(scoped.value.flatMap((p) => p.referrals)))
const shown = computed(() =>
	sortReferrers(scoped.value.filter((p) => matches(p, show.value, search.value)), sort.value, standardOrder.value),
)
const shownTotals = computed(() => totals(shown.value.flatMap((p) => p.referrals)))
const rowTotals = computed(() => new Map(shown.value.map((p) => [p.student, totals(p.referrals)])))
const issues = computed(() => all.value.unlinkedCount + all.value.noCoupon)
const allOpen = computed(() => shown.value.length > 0 && shown.value.every((p) => open.value.has(p.student)))

function toggle(id: string) {
	const s = new Set(open.value)
	s.has(id) ? s.delete(id) : s.add(id)
	open.value = s
}

function toggleAll() {
	open.value = allOpen.value ? new Set() : new Set(shown.value.map((p) => p.student))
}

// Print every referrer's detail, then restore what was open.
let beforePrint: Set<string> | null = null
const onBeforePrint = () => {
	beforePrint = open.value
	open.value = new Set(shown.value.map((p) => p.student))
}
const onAfterPrint = () => {
	if (beforePrint) open.value = beforePrint
	beforePrint = null
}
onMounted(() => {
	window.addEventListener("beforeprint", onBeforePrint)
	window.addEventListener("afterprint", onAfterPrint)
})
onBeforeUnmount(() => {
	window.removeEventListener("beforeprint", onBeforePrint)
	window.removeEventListener("afterprint", onAfterPrint)
})

const usedPct = (p: Referrer) => {
	const t = rowTotals.value.get(p.student)!
	return t.earned ? Math.round((100 * t.used) / t.earned) : 0
}

function exportCsv() {
	const d = data.value
	if (!d) return
	const t = shownTotals.value
	const rows: Cell[][] = [
		[d.title],
		[[summary(props.report), period.value ? `Referred in ${periodLabel(period.value)}` : "All referrals"].filter(Boolean).join(" · ")],
		[`Generated ${date(d.generated_on)}`],
		[],
		["Referrers", "Students Referred", "Coupons", "Amount Earned", "Amount Used", "Available Balance", "Expired", "Not Linked", "Referrals Without Coupon"],
		[shown.value.length, t.students, t.coupons, t.earned, t.used, t.available, t.expired, t.unlinked, t.noCoupon],
		[],
		["SUMMARY BY REFERRER"],
		["S.No", "Referrer ID", "Referrer Name", "Standard", "Batch", "Gender", "Status", "Father Name", "Mobile", "Students Referred", "Coupons", "Earned", "Used", "Available", "Expired", "Not Linked", "Referred Students"],
		...shown.value.map((p, i) => {
			const r = rowTotals.value.get(p.student)!
			return [
				i + 1, p.student, p.student_name, p.standard, p.batch, p.gender, p.status, p.father_name, p.mobile,
				r.students, r.coupons, r.earned, r.used, r.available, r.expired, r.unlinked,
				p.referrals.filter((x) => x.referred_student).map((x) => `${x.referred_name} (${x.referred_student})`).join("; "),
			]
		}),
		[],
		["REFERRAL DETAILS"],
		["S.No", "Referrer ID", "Referrer Name", "Referred Student ID", "Referred Student Name", "Referred Standard", "Referred Batch", "Referred Status", "Referred On", "Coupon", "Amount", "Coupon Status", "Valid Till", "Used On", "Fee Invoice"],
	]
	let n = 0
	for (const p of shown.value) for (const r of p.referrals) {
		rows.push([
			++n, p.student, p.student_name, r.referred_student, r.referred_name, r.referred_standard, r.referred_batch, r.referred_status,
			date(r.referred_on), r.coupon, r.coupon ? r.amount : null, STATUS[r.status].label, date(r.valid_till), date(r.used_date), r.invoice,
		])
	}
	downloadCsv(`${slug(props.report.nav)}_${period.value ? slug(periodLabel(period.value)) : "All"}`, rows)
}

defineExpose({ refresh: load, exportCsv })
</script>

<template>
	<div v-if="error && !data" class="bbr-state error">
		{{ error }}
		<div><button type="button" class="bbr-btn secondary" @click="load">Try again</button></div>
	</div>
	<div v-else-if="!data" class="bbr-state">Loading…</div>
	<div v-else class="bbr-content refr" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title }}</h2>
			<span>{{ period ? `Referred in ${periodLabel(period)}` : "All referrals" }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Referrers</span>
				<span class="bbr-tile-value">{{ num(scoped.length) }}</span>
				<span class="bbr-tile-sub">students who referred</span>
			</div>
			<div class="bbr-tile static">
				<span class="bbr-tile-label">Students referred</span>
				<span class="bbr-tile-value">{{ num(all.students) }}</span>
				<span class="bbr-tile-sub">{{ num(all.coupons) }} coupons issued</span>
			</div>
			<div class="bbr-tile static refr-earned">
				<span class="bbr-tile-label">Amount earned</span>
				<span class="bbr-tile-value">{{ rupees(all.earned) }}</span>
				<span class="bbr-tile-sub">all coupons</span>
			</div>
			<button type="button" class="bbr-tile refr-used" :class="{ active: show === 'used' }" @click="show = show === 'used' ? 'all' : 'used'">
				<span class="bbr-tile-label">Amount used</span>
				<span class="bbr-tile-value">{{ rupees(all.used) }}</span>
				<span class="bbr-tile-sub">{{ num(all.usedCount) }} coupons on fee invoices</span>
			</button>
			<button type="button" class="bbr-tile refr-avail" :class="{ active: show === 'available' }" @click="show = show === 'available' ? 'all' : 'available'">
				<span class="bbr-tile-label">Available balance</span>
				<span class="bbr-tile-value">{{ rupees(all.available) }}</span>
				<span class="bbr-tile-sub">{{ num(all.availableCount) }} unused coupons</span>
			</button>
			<button type="button" class="bbr-tile" :class="{ active: show === 'expired' }" @click="show = show === 'expired' ? 'all' : 'expired'">
				<span class="bbr-tile-label">Expired</span>
				<span class="bbr-tile-value">{{ rupees(all.expired) }}</span>
				<span class="bbr-tile-sub">{{ num(all.expiredCount) }} coupons</span>
			</button>
			<button v-if="issues" type="button" class="bbr-tile warn" :class="{ active: show === 'issues' }" @click="show = show === 'issues' ? 'all' : 'issues'">
				<span class="bbr-tile-label">Needs attention</span>
				<span class="bbr-tile-value">{{ num(issues) }}</span>
				<span class="bbr-tile-sub">
					<span v-if="all.noCoupon">{{ all.noCoupon }} referrals without coupon</span>
					<span v-if="all.unlinkedCount">{{ all.unlinkedCount }} coupons not linked ({{ rupees(all.unlinked) }})</span>
				</span>
			</button>
		</section>

		<div class="bday-toolbar">
			<label class="bday-sort">
				Referred in
				<select v-model="period">
					<option value="">All months</option>
					<option v-for="p in periodList" :key="p.key" :value="p.key">{{ p.label }} ({{ p.count }})</option>
				</select>
			</label>
			<div class="bday-chips" role="group" aria-label="Show">
				<button v-for="s in SHOW" :key="s.key" type="button" :class="{ active: show === s.key }" @click="show = s.key">{{ s.label }}</button>
			</div>
			<input v-model="search" type="search" class="bday-search" placeholder="Search referrer, referred student, coupon, invoice…" aria-label="Search referrals" />
			<label class="bday-sort">
				Sort
				<select v-model="sort">
					<option v-for="o in SORTS" :key="o.key" :value="o.key">{{ o.label }}</option>
				</select>
			</label>
			<button type="button" class="bbr-btn secondary refr-expand" :disabled="!shown.length" @click="toggleAll">
				{{ allOpen ? "Collapse all" : "Expand all" }}
			</button>
			<span class="bday-count">{{ shown.length }} {{ shown.length === 1 ? "referrer" : "referrers" }}</span>
		</div>

		<div v-if="shown.length" class="bday-list-wrap">
			<table class="bday-list refr-list">
				<thead>
					<tr>
						<th class="c-toggle"><span class="sr-only">Details</span></th>
						<th class="c-num">#</th>
						<th>Referrer</th>
						<th>Standard</th>
						<th>Batch</th>
						<th class="c-parent">Father · Mobile</th>
						<th class="c-num">Referred</th>
						<th class="c-amt">Earned</th>
						<th class="c-amt">Used</th>
						<th class="c-amt">Available</th>
						<th class="c-amt">Expired</th>
						<th class="c-bar">Used %</th>
					</tr>
				</thead>
				<tbody v-for="(p, i) in shown" :key="p.student" :class="{ open: open.has(p.student) }">
					<tr class="refr-row" @click="toggle(p.student)">
						<td class="c-toggle">
							<button type="button" :aria-expanded="open.has(p.student)" :aria-label="`Show referrals of ${p.student_name}`" @click.stop="toggle(p.student)">
								{{ open.has(p.student) ? "▾" : "▸" }}
							</button>
						</td>
						<td class="c-num">{{ i + 1 }}</td>
						<td class="c-name">
							<b :title="p.student_name">{{ cleanName(p.student_name) }}</b>
							<small>
								<a :href="docLink(tuitionUrl, 'student', p.student)" target="_blank" rel="noopener" @click.stop>{{ p.student }}</a>
								<span v-if="p.status !== 'Active'" class="refr-pill is-muted">{{ p.status }}</span>
							</small>
						</td>
						<td>{{ p.standard }}</td>
						<td>{{ p.batch || "–" }}</td>
						<td class="c-parent">{{ p.father_name || "–" }}<small v-if="p.mobile">{{ p.mobile }}</small></td>
						<td class="c-num"><b>{{ rowTotals.get(p.student)!.students }}</b></td>
						<td class="c-amt">{{ rupees(rowTotals.get(p.student)!.earned) }}</td>
						<td class="c-amt is-used">{{ rupees(rowTotals.get(p.student)!.used) }}</td>
						<td class="c-amt is-avail">{{ rupees(rowTotals.get(p.student)!.available) }}</td>
						<td class="c-amt is-exp">{{ rowTotals.get(p.student)!.expired ? rupees(rowTotals.get(p.student)!.expired) : "–" }}</td>
						<td class="c-bar">
							<span class="refr-bar" :title="`${usedPct(p)}% of earned amount used`"><span :style="{ width: `${usedPct(p)}%` }"></span></span>
							<small>{{ usedPct(p) }}%</small>
						</td>
					</tr>
					<tr v-if="open.has(p.student)" class="refr-detail-row">
						<td colspan="12">
							<table class="refr-detail">
								<thead>
									<tr>
										<th>Referred student</th>
										<th>Std · Batch</th>
										<th>Referred on</th>
										<th>Coupon</th>
										<th class="c-amt">Amount</th>
										<th>Status</th>
										<th>Valid till</th>
										<th>Used on</th>
										<th>Fee invoice</th>
									</tr>
								</thead>
								<tbody>
									<tr v-for="(r, j) in p.referrals" :key="r.coupon || r.referred_student || j" :class="`is-${r.status}`">
										<td class="c-name">
											<template v-if="r.referred_student">
												<b :title="r.referred_name || ''">{{ cleanName(r.referred_name || r.referred_student) }}</b>
												<small>
													<a :href="docLink(tuitionUrl, 'student', r.referred_student)" target="_blank" rel="noopener">{{ r.referred_student }}</a>
													<span v-if="r.referred_status && r.referred_status !== 'Active'" class="refr-pill is-muted">{{ r.referred_status }}</span>
												</small>
											</template>
											<i v-else class="refr-muted" title="This coupon was made by hand without a referred student">Manual coupon</i>
										</td>
										<td>{{ [r.referred_standard, r.referred_batch && `Batch ${r.referred_batch}`].filter(Boolean).join(" · ") || "–" }}</td>
										<td>{{ date(r.referred_on) || "–" }}</td>
										<td>
											<a v-if="r.coupon" :href="docLink(tuitionUrl, 'referral-coupon-code', r.coupon)" target="_blank" rel="noopener">{{ r.coupon }}</a>
											<span v-else>–</span>
										</td>
										<td class="c-amt">{{ r.coupon ? rupees(r.amount) : "–" }}</td>
										<td><span class="refr-pill" :class="`is-${r.status}`" :title="STATUS[r.status].hint">{{ STATUS[r.status].label }}</span></td>
										<td>{{ date(r.valid_till) || "–" }}</td>
										<td>{{ date(r.used_date) || "–" }}</td>
										<td>
											<a v-if="r.invoice" :href="docLink(tuitionUrl, 'fee-invoice', r.invoice)" target="_blank" rel="noopener">{{ r.invoice }}</a>
											<span v-else>–</span>
											<small v-if="r.invoice_student && r.invoice_student !== p.student" class="refr-muted">for {{ r.invoice_student }}</small>
										</td>
									</tr>
								</tbody>
							</table>
						</td>
					</tr>
				</tbody>
				<tfoot>
					<tr>
						<td colspan="6">Total · {{ shown.length }} referrers</td>
						<td class="c-num">{{ shownTotals.students }}</td>
						<td class="c-amt">{{ rupees(shownTotals.earned) }}</td>
						<td class="c-amt">{{ rupees(shownTotals.used) }}</td>
						<td class="c-amt">{{ rupees(shownTotals.available) }}</td>
						<td class="c-amt">{{ rupees(shownTotals.expired) }}</td>
						<td class="c-bar"><small>{{ shownTotals.earned ? Math.round((100 * shownTotals.used) / shownTotals.earned) : 0 }}%</small></td>
					</tr>
				</tfoot>
			</table>
		</div>
		<div v-else class="bbr-state">No referrals match these filters.</div>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">
			Generated {{ date(data.generated_on) }} · {{ summary(report) || "All students" }}. Standard, Batch and Gender filter the <b>referrer</b>.<br />
			Each referral gives the referrer a coupon (normally ₹500). <b>Earned</b> is every coupon; <b>Used</b> is redeemed on a
			submitted fee invoice; <b>Available</b> is unused and still valid; <b>Expired</b> is unused past its valid till date.
			<b>Referred on</b> is the referred student's admission date. <b>Needs attention</b>: a referral that never got a coupon,
			or a coupon missing from the referrer's coupon table (it cannot be redeemed until it is added there).
		</p>
	</div>
</template>
