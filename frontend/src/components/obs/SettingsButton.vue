<script setup>
import { useI18n } from 'vue-i18n'
import { PhGear } from '@phosphor-icons/vue'

const { t } = useI18n()
</script>

<template>
  <!-- The pseudo-element widens the touch target past the 32px box without changing the layout -->
  <button
    type="button"
    disabled
    :title="t('settings.open')"
    :aria-label="t('settings.open')"
    class="obs-tr relative flex h-8 w-8 items-center justify-center rounded-sm border border-control text-muted-foreground before:absolute before:-inset-1.5 before:content-[''] enabled:hover:border-amber enabled:hover:text-foreground enabled:active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
  >
    <PhGear class="h-3.5 w-3.5" aria-hidden="true" />
  </button>
</template>
