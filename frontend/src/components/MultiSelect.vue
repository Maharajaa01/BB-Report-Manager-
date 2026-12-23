<script setup lang="ts">
/**
 * A dropdown of checkboxes. The value is a comma-separated string ("" = all),
 * which is what the URL query and the API (`_as_list`) both expect.
 */
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

const props = defineProps<{
	value: string
	options: { value: string; label: string }[]
	/** Shown when nothing is picked, e.g. "All Standards". */
	allLabel: string
}>()

const emit = defineEmits<{ change: [value: string] }>()

const open = ref(false)
const root = ref<HTMLElement | null>(null)

const selected = computed(() => new Set(props.value ? props.value.split(",").filter(Boolean) : []))

const summary = computed(() => {
	const picked = props.options.filter((o) => selected.value.has(o.value))
	if (!picked.length || picked.length === props.options.length) return props.allLabel
	if (picked.length <= 2) return picked.map((o) => o.label).join(", ")
	return `${picked.length} selected`
})

function toggle(v: string) {
	const next = new Set(selected.value)
	if (next.has(v)) next.delete(v)
	else next.add(v)
	// Keep the options' order, and treat "everything ticked" as "all".
	const values = props.options.map((o) => o.value).filter((o) => next.has(o))
	emit("change", values.length === props.options.length ? "" : values.join(","))
}

function clear() {
	emit("change", "")
}

function onDocClick(e: MouseEvent) {
	if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false
}
function onKey(e: KeyboardEvent) {
	if (e.key === "Escape") open.value = false
}
onMounted(() => {
	document.addEventListener("mousedown", onDocClick)
	document.addEventListener("keydown", onKey)
})
onBeforeUnmount(() => {
	document.removeEventListener("mousedown", onDocClick)
	document.removeEventListener("keydown", onKey)
})
</script>

<template>
	<div ref="root" class="bbr-multi">
		<button
			type="button"
			class="bbr-multi-toggle"
			:aria-expanded="open"
			aria-haspopup="listbox"
			:title="summary"
			@click="open = !open"
		>
			<span>{{ summary }}</span>
			<span aria-hidden="true">▾</span>
		</button>
		<div v-if="open" class="bbr-multi-menu" role="listbox" aria-multiselectable="true">
			<label class="bbr-multi-opt all">
				<input type="checkbox" :checked="!selected.size" @change="clear" />
				{{ allLabel }}
			</label>
			<label v-for="o in options" :key="o.value" class="bbr-multi-opt">
				<input type="checkbox" :checked="selected.has(o.value)" @change="toggle(o.value)" />
				{{ o.label }}
			</label>
		</div>
	</div>
</template>
