<script setup>
/*
 * A scanner pass over the frame. The line moves at constant speed and drags a long glow behind it,
 * so every row it has passed lights up and then fades over the same time: an afterglow, not a band.
 * The pass runs past the bottom edge until the glow has left the frame, rests, and starts again.
 * The centre box stays faint until the line crosses it, then tightens and brightens and lets go.
 */
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <div class="survey" role="status">
    <span class="sr-only">{{ t('viewer.loading') }}</span>
    <div class="veil" aria-hidden="true" />
    <div class="sweep" aria-hidden="true"><i class="glow" /><i class="line" /></div>
    <div class="box" aria-hidden="true"><i /><i /><i /><i /></div>
  </div>
</template>

<style scoped>
/*
 * Cycle 3 s: 0–85 % the pass, 85–100 % rest. The line travels from the top edge (-100 %) to 1.4 frame
 * heights (40 %), so the 40 %-tall glow fully clears the bottom. It crosses the middle at
 * (50 / 140) * 85 % ≈ 30 % of the cycle, which is where the box locks.
 */
.survey { position: absolute; inset: 0; overflow: hidden; --cycle: 3s; }

/* A light veil while loading: the placeholder reads as not ready, and the afterglow has room to show */
.veil { position: absolute; inset: 0; background: hsl(var(--overlay) / .25); }

.sweep { position: absolute; inset: 0; animation: pass var(--cycle) infinite; }
.glow {
  position: absolute; left: 0; right: 0; bottom: 0; height: 40%;
  background: linear-gradient(to bottom,
    hsl(var(--amber-bright) / 0) 0%,
    hsl(var(--amber-bright) / .05) 30%,
    hsl(var(--amber-bright) / .14) 60%,
    hsl(var(--amber-bright) / .3) 85%,
    hsl(var(--amber-bright) / .5) 100%);
}
.line {
  position: absolute; left: 0; right: 0; bottom: 0; height: 2px;
  background: hsl(var(--amber-bright));
  box-shadow: 0 0 8px 1px hsl(var(--glow) / .7), 0 0 22px 2px hsl(var(--glow) / .35);
}

.box {
  position: absolute; left: 50%; top: 50%; width: 30px; height: 30px; translate: -50% -50%;
  filter: drop-shadow(0 0 1.5px hsl(var(--overlay) / .9)) drop-shadow(0 0 6px hsl(var(--glow) / .5));
  animation: acquire var(--cycle) infinite;
}
.box i { position: absolute; width: 9px; height: 9px; border: 0 solid hsl(var(--amber-bright)); }
.box i:nth-child(1) { top: 0; left: 0; border-top-width: 2px; border-left-width: 2px; }
.box i:nth-child(2) { top: 0; right: 0; border-top-width: 2px; border-right-width: 2px; }
.box i:nth-child(3) { bottom: 0; right: 0; border-bottom-width: 2px; border-right-width: 2px; }
.box i:nth-child(4) { bottom: 0; left: 0; border-bottom-width: 2px; border-left-width: 2px; }

@keyframes pass {
  0%   { transform: translateY(-100%); opacity: 0; animation-timing-function: linear; }
  3%   { opacity: 1; animation-timing-function: linear; }
  85%  { transform: translateY(40%); opacity: 1; }
  100% { transform: translateY(40%); opacity: 1; }
}
@keyframes acquire {
  0%, 27% { opacity: .3; scale: 1.2; animation-timing-function: cubic-bezier(.23, 1, .32, 1); }
  33%     { opacity: 1;  scale: 1; }
  44%     { opacity: 1;  scale: 1; animation-timing-function: ease-out; }
  64%, 100% { opacity: .3; scale: 1.2; }
}

@media (prefers-reduced-motion: reduce) {
  .sweep { display: none; }
  .box { animation: breathe 1.4s ease-in-out infinite alternate; scale: 1; }
}
@keyframes breathe { from { opacity: .45; } to { opacity: 1; } }
</style>
