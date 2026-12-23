<script setup lang="ts">
/** Round student photo (proxied from the tuition site), initials when there is none. */
import { computed, ref, watch } from "vue"

import { studentPhotoUrl } from "@/api/reports"
import type { BirthdayStudent } from "@/api/types"
import { cleanName, initials } from "@/lib/birthdays"

const props = defineProps<{ s: BirthdayStudent; size?: number }>()

const failed = ref(false)
watch(() => props.s.photo, () => (failed.value = false))

const photo = computed(() => (props.s.photo && !failed.value ? studentPhotoUrl(props.s.student, props.s.photo) : null))
const name = computed(() => cleanName(props.s.student_name || props.s.student))
</script>

<template>
	<span class="bday-avatar" :class="{ girl: s.gender === 'Girls', today: s.days_until === 0 }" :style="{ '--size': `${size ?? 40}px` }">
		<img v-if="photo" :src="photo" :alt="name" loading="lazy" decoding="async" @error="failed = true" />
		<span v-else aria-hidden="true">{{ initials(name) }}</span>
	</span>
</template>
