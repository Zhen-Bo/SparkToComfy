<script setup>
import { useI18n } from 'vue-i18n'
import { dimsKnown, outputDims } from '@/stores/catalog'
import { connection } from '@/stores/connection'
import SettingsButton from '@/components/obs/SettingsButton.vue'
import ParameterFields from '@/components/obs/ParameterFields.vue'
import GenerateButton from '@/components/obs/GenerateButton.vue'
import OfflineOverlay from '@/components/obs/OfflineOverlay.vue'

const { t } = useI18n()
</script>

<template>
  <aside class="obs-panel flex min-h-0 flex-col border-r border-hairline" :aria-label="t('panel.aria')">
    <div class="flex items-center justify-between gap-3 border-b border-hairline px-5 py-4">
      <div class="flex min-w-0 items-center gap-2.5">
        <h1 class="font-disp text-[18px] tracking-[.12em]" translate="no"><span class="text-foreground">Spark</span><span class="text-amber-bright">To</span><span class="text-foreground">Comfy</span></h1>
        <p class="flex" role="status">
          <span
            class="flex items-center gap-1 whitespace-nowrap rounded-sm border px-1.5 py-px font-sans text-[11px] font-bold tracking-[.12em]"
            :class="connection.comfyOnline ? 'border-amber-dim text-amber' : 'border-destructive/60 text-destructive'"
          >
            <span
              class="inline-block h-1 w-1 rounded-full"
              :class="connection.comfyOnline ? 'bg-amber' : 'animate-pulse bg-destructive'"
              aria-hidden="true"
            />
            {{ t(connection.comfyOnline ? 'offline.badge.online' : 'offline.badge.offline') }}
          </span>
        </p>
      </div>
      <SettingsButton />
    </div>

    <!-- Keep the header outside the offline mask; covered controls also need inert to block keyboard access. -->
    <div class="relative flex min-h-0 flex-1 flex-col">
    <ParameterFields />

    <div class="border-t border-hairline px-5 pb-4 pt-3" :inert="!connection.comfyOnline || null">
      <div class="mb-2.5 flex items-baseline justify-between font-mono">
        <span class="text-[11px] tracking-[.1em] text-muted-foreground">{{ t('panel.outputSize') }}</span>
        <span class="text-[14px] font-semibold text-amber-bright tabular-nums" translate="no">{{ dimsKnown ? `${outputDims.width} × ${outputDims.height}` : '—' }}</span>
      </div>
      <GenerateButton />
    </div>

    <OfflineOverlay />
    </div>
  </aside>
</template>
