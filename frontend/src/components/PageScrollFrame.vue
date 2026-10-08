<template>
  <section class="page-scroll-frame">
    <div class="page-scroll-frame__fixed">
      <slot name="fixed" />
    </div>
    <div class="page-scroll-frame__body">
      <div class="page-scroll-frame__content"><slot /></div>
    </div>
  </section>
</template>

<style scoped>
.page-scroll-frame {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  height: 100%;
  min-height: 0;
}

.page-scroll-frame__fixed {
  position: relative;
  z-index: 1;
  min-width: 0;
  padding: 0 30px;
  background: #fff;
}

.page-scroll-frame__body {
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0 30px 24px;
}

.page-scroll-frame__content {
  display: grid;
  gap: 18px;
  min-height: min-content;
}

@media (max-width: 720px) {
  .page-scroll-frame__fixed { padding: 0 16px; }
  .page-scroll-frame__body { padding: 0 16px 18px; }
}
</style>