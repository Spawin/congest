<script setup>
import { STATUS_CLASSES } from '../format'

defineProps({ status: { type: String, required: true }, label: { type: String, required: true } })
</script>

<template>
  <span class="badge" :class="STATUS_CLASSES[status] || 'text-bg-secondary'">{{ label }}</span>
</template>
