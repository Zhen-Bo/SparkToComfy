<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { PhImageBroken } from '@phosphor-icons/vue'
import { thumbUrl } from '@/lib/imageUrl'

const props = defineProps({
  url: { type: String, default: null }, // the server's image URL; null for a record without an image
  px: { type: Number, required: true }, // the tile's width in CSS px, which picks the thumbnail size
})

const { t } = useI18n()
const src = computed(() => (props.url ? thumbUrl(props.url, props.px) : null))
const failed = ref(false)
</script>

<template>
  <div class="relative overflow-hidden border border-hairline bg-plate-bg">
    <template v-if="src && !failed">
      <!-- Both layers use one URL, so the thumbnail downloads once -->
      <img
        :src="src"
        loading="lazy"
        decoding="async"
        alt=""
        aria-hidden="true"
        class="pointer-events-none absolute inset-0 h-full w-full scale-125 object-cover blur-[16px] brightness-[.45] saturate-[.8]"
      />
      <img :src="src" class="relative h-full w-full object-contain" loading="lazy" decoding="async" alt="" @error="failed = true" />
    </template>
    <div
      v-else-if="failed"
      class="flex h-full w-full flex-col items-center justify-center gap-2 px-2 text-center"
      role="img"
      :aria-label="t('history.thumbFailed')"
    >
      <PhImageBroken class="h-6 w-6 text-ink-faint" aria-hidden="true" />
      <p class="text-[11px] leading-snug text-muted-foreground">{{ t('history.thumbFailed') }}</p>
    </div>
  </div>
</template>
