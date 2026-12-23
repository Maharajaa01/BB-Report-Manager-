<script setup lang="ts">
/**
 * One page of the Admin "Enquiry & Joiners Count List" register: black-and-white grid
 * inside a coloured frame (green 6th-9th, blue Boys, magenta Girls), each month split
 * into E (enquiries) and J (joined).
 */
import { computed } from "vue"

import type { AdminDetailQuery, AdminEnquiryReport, AdminEnquirySection, EJ, MonthColumn } from "@/api/types"
import { num } from "@/lib/format"

const props = defineProps<{
	data: AdminEnquiryReport
	section: AdminEnquirySection
	batch: string
	/** Show one figure only (separate Total Enquiry / Total Joiners sheets). */
	only?: "e" | "j"
	/** Overrides the register title (the separate sheets have their own). */
	title?: string
}>()
const emit = defineEmits<{ open: [q: AdminDetailQuery] }>()

const FRAME = { junior: "#00a651", senior_boys: "#2e3192", senior_girls: "#ec008c" }
const BADGE = { junior: "BOYS & GIRLS", senior_boys: "BOYS", senior_girls: "GIRLS" }
const STD_LABEL = { junior: "6th To 9th - STD", senior_boys: "10th To 12th - STD", senior_girls: "10th To 12th - STD" }

const frame = computed(() => FRAME[props.section.key])
const colOf = (key: string | null) => props.data.columns.find((c) => c.key === key)
const monthName = (c: MonthColumn | undefined) => (c ? `${c.month} ${c.year}` : "Whole period")

function open(cell: EJ | null, which: "e" | "j", label: string, month: string | null, row: string | null) {
	if (!cell || !cell[which]) return
	emit("open", {
		kind: which === "e" ? "enquiry" : "joined",
		row,
		month,
		section: row ? null : props.section.key,
		label: [which === "e" ? "Enquiries" : "Joined", label, monthName(colOf(month))].join(" · "),
	})
}
const cls = (cell: EJ | null, which: "e" | "j") => ["num", { zero: cell?.[which] === 0, clickable: !!cell?.[which] }]
const val = (cell: EJ | null, which: "e" | "j") => (cell ? num(cell[which]) : "")
const shown = computed<("e" | "j")[]>(() => (props.only ? [props.only] : ["e", "j"]))
const span = computed(() => shown.value.length)
</script>

<template>
	<section class="bbr-enq-sheet" :style="{ '--frame': frame }">
		<header class="bbr-enq-head">
			<div class="bbr-enq-badge">{{ BADGE[section.key] }}</div>
			<div class="bbr-enq-titles">
				<p class="bbr-enq-company">{{ data.subtitle }}</p>
				<h1 class="bbr-enq-title">{{ title || data.title }}</h1>
				<p class="bbr-enq-std">{{ STD_LABEL[section.key] }}</p>
			</div>
			<div class="bbr-enq-box">
				<div class="bbr-enq-year">{{ data.academic_year_label }}</div>
				<div>Batch : {{ batch ? batch.split(",").join(", ") : "All" }}</div>
				<div v-if="only !== 'j'" class="bbr-enq-legend"><i></i>E - ENQUIRY</div>
				<div v-if="only !== 'e'" class="bbr-enq-legend"><i></i>J - JOINED</div>
			</div>
		</header>
		<div class="bbr-sheet-scroll">
			<table class="bbr-enq-table">
				<thead>
					<tr>
						<th :rowspan="only ? 1 : 2" class="col-sno">S.No</th>
						<th :rowspan="only ? 1 : 2" class="col-std">STD</th>
						<th v-for="c in data.columns" :key="c.key" :colspan="span" :title="monthName(c)">{{ c.label }}</th>
						<th :colspan="span" class="col-total">TOTAL</th>
					</tr>
					<tr v-if="!only" class="bbr-enq-ej">
						<template v-for="c in data.columns" :key="c.key"><th>E</th><th>J</th></template>
						<th class="col-total">E</th><th class="col-total">J</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in section.rows" :key="row.key">
						<td class="col-sno">{{ row.idx }}.</td>
						<td class="col-std">{{ row.label }}</td>
						<template v-for="c in data.columns" :key="c.key">
							<td
								v-for="w in shown"
								:key="w"
								:class="[cls(row.values[c.key], w), { j: w === 'j' && !only }]"
								@click="open(row.values[c.key], w, row.label, c.key, row.key)"
							>
								{{ val(row.values[c.key], w) }}
							</td>
						</template>
						<td
							v-for="w in shown"
							:key="w"
							class="col-total"
							:class="[cls(row.total, w), { j: w === 'j' && !only }]"
							@click="open(row.total, w, row.label, null, row.key)"
						>
							{{ num(row.total[w]) }}
						</td>
					</tr>
				</tbody>
				<tfoot>
					<tr>
						<td class="col-sno"></td>
						<td class="col-std">TOTAL</td>
						<template v-for="c in data.columns" :key="c.key">
							<td
								v-for="w in shown"
								:key="w"
								:class="[cls(section.totals.values[c.key], w), { j: w === 'j' && !only }]"
								@click="open(section.totals.values[c.key], w, section.label, c.key, null)"
							>
								{{ val(section.totals.values[c.key], w) }}
							</td>
						</template>
						<td
							v-for="w in shown"
							:key="w"
							class="col-total"
							:class="[cls(section.totals.total, w), { j: w === 'j' && !only }]"
							@click="open(section.totals.total, w, section.label, null, null)"
						>
							{{ num(section.totals.total[w]) }}
						</td>
					</tr>
				</tfoot>
			</table>
		</div>
	</section>
</template>
