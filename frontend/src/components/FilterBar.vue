<script setup lang="ts">
import { computed } from "vue"

import type { FilterOptions, Filters } from "@/api/types"
import { MONTHS, monthsBetween } from "@/lib/format"

import MultiSelect from "./MultiSelect.vue"

const props = defineProps<{
	options: FilterOptions
	filters: Filters
	student: boolean
	canExport: boolean
	/** Hide Academic Year and list all twelve months (e.g. birth month). */
	yearless?: boolean
	/** Hide Month too. */
	monthless?: boolean
	/** Hide Batch. */
	batchless?: boolean
}>()

const emit = defineEmits<{
	change: [key: keyof Filters, value: string]
	refresh: []
	export: []
	print: []
}>()

const months = computed(() => {
	if (props.yearless) return MONTHS
	const year = props.options.academic_years.find((y) => y.name === props.filters.academic_year)
	return year ? monthsBetween(year.start_date, year.end_date) : MONTHS
})

const standardOptions = computed(() => props.options.standards.map((s) => ({ value: s.name, label: s.name })))
const batchOptions = computed(() => props.options.batches.map((b) => ({ value: b.name, label: `Batch ${b.name}` })))

function onChange(key: keyof Filters, e: Event) {
	emit("change", key, (e.target as HTMLSelectElement).value)
}
</script>

<template>
	<section class="bbr-filters" aria-label="Filters">
		<label v-if="!yearless">
			Academic Year
			<select :value="filters.academic_year" @change="onChange('academic_year', $event)">
				<option v-for="y in options.academic_years" :key="y.name" :value="y.name">{{ y.name }}</option>
			</select>
		</label>
		<label v-if="!monthless">
			Month
			<select :value="filters.month" @change="onChange('month', $event)">
				<option value="">All Months</option>
				<option v-for="m in months" :key="m" :value="m">{{ m }}</option>
			</select>
		</label>
		<template v-if="student">
			<div class="bbr-filter">
				<span>Standard</span>
				<MultiSelect
					:value="filters.standard"
					:options="standardOptions"
					all-label="All Standards"
					@change="emit('change', 'standard', $event)"
				/>
			</div>
			<div v-if="!batchless" class="bbr-filter">
				<span>Batch</span>
				<MultiSelect
					:value="filters.batch"
					:options="batchOptions"
					all-label="All Batches"
					@change="emit('change', 'batch', $event)"
				/>
			</div>
			<label>
				Gender
				<select :value="filters.gender" @change="onChange('gender', $event)">
					<option value="">All</option>
					<option v-for="g in options.genders" :key="g" :value="g">{{ g }}</option>
				</select>
			</label>
		</template>
		<div class="bbr-filter-actions">
			<button type="button" @click="emit('refresh')">Refresh</button>
			<button v-if="canExport" type="button" class="secondary" @click="emit('export')">Export to Excel</button>
			<button type="button" class="secondary" @click="emit('print')">Print</button>
		</div>
	</section>
</template>
