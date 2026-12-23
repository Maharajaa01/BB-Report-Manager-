<script setup lang="ts">
/** Compact birthday card: small photo on the left, details on the right. */
import { computed } from "vue"

import type { BirthdayStudent } from "@/api/types"
import BirthdayAvatar from "@/components/BirthdayAvatar.vue"
import { cleanName, dayMonth, studentLink, whatsappLink, whenLabel, whenTone } from "@/lib/birthdays"

const props = defineProps<{ s: BirthdayStudent; tuitionUrl: string }>()

const name = computed(() => cleanName(props.s.student_name || props.s.student))
const when = computed(() => whenLabel(props.s))
const tone = computed(() => whenTone(props.s))
const wa = computed(() => whatsappLink(props.s.whatsapp, props.s.student_name || ""))
</script>

<template>
	<article class="bday-card" :class="[tone && `is-${tone}`]">
		<BirthdayAvatar :s="s" :size="56" />
		<div class="bday-body">
			<h3 class="bday-name" :title="s.student_name">{{ name }}</h3>
			<p class="bday-meta">
				{{ s.standard }}<template v-if="s.batch"> · Batch {{ s.batch }}</template>
			</p>
			<p class="bday-meta">
				<b class="bday-day">{{ dayMonth(s.date_of_birth) }}</b> · Turns <b>{{ s.turns }}</b>
				<span v-if="when" class="bday-when">{{ when }}</span>
			</p>
		</div>
		<div class="bday-actions">
			<a v-if="wa" class="bday-wa" :href="wa" target="_blank" rel="noopener" title="Send birthday wishes on WhatsApp" aria-label="Send wishes on WhatsApp">💬</a>
			<a class="bday-open" :href="studentLink(tuitionUrl, s.student)" target="_blank" rel="noopener" :title="`Open ${s.student}`" aria-label="Open student record">↗</a>
		</div>
	</article>
</template>
