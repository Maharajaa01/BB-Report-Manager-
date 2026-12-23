<script setup lang="ts">
/**
 * Server-described list sheets: HR recruitment & joining (Job Enquiry, Registration Fees, Staff Joined,
 * Skills) and the Admin Worst Class and Parent Occupation reports.
 * The server describes the whole sheet: tiles, one chip filter (group_key), bar lists and the table.
 */
import { computed, ref, watch } from "vue"

import { getReport } from "@/api/reports"
import type { HrListReport } from "@/api/types"
import BarList from "@/components/BarList.vue"
import DataTable from "@/components/DataTable.vue"
import { cellText, tileValue } from "@/lib/cells"
import { type Cell, downloadCsv, slug } from "@/lib/csv"
import { date } from "@/lib/format"
import type { ReportDef } from "@/lib/reports"
import { options, useFilters } from "@/lib/store"

const props = defineProps<{ report: ReportDef }>()

const { filters, apiFilters, summary } = useFilters()
const data = ref<HrListReport | null>(null)
const error = ref("")
const loading = ref(false)
const group = ref("")
const search = ref("")
let controller: AbortController | null = null

const sent = computed(() => apiFilters(props.report))

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await getReport<HrListReport>(props.report.key, sent.value, controller.signal)
		if (group.value && !data.value.groups.some((g) => g.value === group.value)) group.value = ""
	} catch (e) {
		if ((e as Error).name === "AbortError") return
		data.value = null
		error.value = (e as Error).message
	} finally {
		loading.value = false
	}
}

watch(() => JSON.stringify(sent.value), load, { immediate: true })

const shown = computed(() => {
	const d = data.value
	if (!d) return []
	const q = search.value.trim().toLowerCase()
	return d.rows.filter(
		(r) =>
			(!group.value || !d.group_key || r[d.group_key] === group.value) &&
			(!q || d.search_keys.some((k) => String(r[k] ?? "").toLowerCase().includes(q))),
	)
})

const nounOf = (n: number) => {
	const w = data.value?.noun || "record"
	if (n === 1 || w === "staff") return w
	if (w.endsWith("y")) return `${w.slice(0, -1)}ies`
	return w.endsWith("s") ? `${w}es` : `${w}s`
}

function pick(value: string | undefined) {
	if (!value) return
	group.value = group.value === value ? "" : value
}

function exportCsv() {
	const d = data.value
	if (!d) return
	const out: Cell[][] = [
		[d.title],
		[`ACADEMIC YEAR : ${d.academic_year_label}`],
		[summary(props.report)],
		[`Generated ${date(d.generated_on)}`],
		...(group.value ? [[`${d.group_label}: ${group.value}`]] : []),
		[],
		d.tiles.map((t) => t.label),
		d.tiles.map((t) => tileValue({ ...t, open: null })),
		[],
		["S.No", ...d.columns.map((c) => c.label)],
		...shown.value.map((r, i) => [i + 1, ...d.columns.map((c) => (c.num ? (r[c.key] as number) : cellText(r[c.key], c)))]),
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
	<div v-else class="bbr-content refr hrl" :class="{ 'is-loading': loading }">
		<header class="refr-head">
			<h2>{{ data.title }}</h2>
			<span>{{ data.subtitle }} · Academic Year {{ data.academic_year_label }}{{ filters.month ? ` · ${filters.month}` : "" }}</span>
		</header>

		<section class="bbr-tiles refr-tiles" aria-label="Summary">
			<component
				:is="t.open?.group ? 'button' : 'div'"
				v-for="t in data.tiles"
				:key="t.label"
				:type="t.open?.group ? 'button' : undefined"
				class="bbr-tile"
				:class="{ static: !t.open?.group, active: !!t.open?.group && group === t.open.group }"
				@click="pick(t.open?.group)"
			>
				<span class="bbr-tile-label">{{ t.label }}</span>
				<span class="bbr-tile-value">{{ tileValue({ ...t, open: null }) }}</span>
				<span class="bbr-tile-sub">{{ t.sub }}</span>
			</component>
		</section>

		<div v-if="data.bars.length && data.rows.length" class="hrl-bars">
			<BarList v-for="b in data.bars" :key="b.title" :title="b.title" :rows="b.rows" :limit="b.limit" />
		</div>

		<div class="bday-toolbar">
			<div v-if="data.group_key" class="bday-chips hrl-chips" role="group" :aria-label="data.group_label">
				<button type="button" :class="{ active: !group }" @click="group = ''">All ({{ data.rows.length }})</button>
				<button
					v-for="g in data.groups"
					:key="g.value"
					type="button"
					:class="{ active: group === g.value }"
					@click="group = g.value"
				>
					{{ g.value }} ({{ g.count }})
				</button>
			</div>
			<input v-model="search" type="search" class="bday-search" placeholder="Search…" aria-label="Search" />
			<span class="bday-count">{{ shown.length }} {{ nounOf(shown.length) }}</span>
		</div>

		<DataTable
			:columns="data.columns"
			:rows="shown"
			:link-key="data.link_key"
			:link-base="data.site === 'tuition' ? (options.data?.tuition_site_url ?? '') : ''"
			numbered
			:empty="data.rows.length ? 'Nothing matches these filters.' : `No ${nounOf(2)} in this period.`"
		/>
		<p v-if="error" class="bbr-state error">{{ error }}</p>

		<p class="bbr-footnote">Generated {{ date(data.generated_on) }} · {{ summary(report) }}.<br />{{ data.footnote }}</p>
	</div>
</template>

<style scoped>
.hrl-bars { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
.hrl-chips { flex-wrap: wrap; border-radius: 16px; }
.hrl-chips button.active { background: var(--accent, #2e3192); }
.bbr-tile.active { border-color: var(--accent, #2e3192); box-shadow: inset 0 0 0 1px var(--accent, #2e3192); }
@media print {
	.bday-toolbar { display: none !important; }
}
</style>
