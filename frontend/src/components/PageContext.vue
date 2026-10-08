<template>
  <section class="page-context">
    <slot />
  </section>
</template>

<style scoped>
.page-context :slotted(.page-heading),
.page-context :slotted(.dashboard-heading) {
  margin-top: 0;
  margin-bottom: 0;
}

.page-context :slotted(.filter-bar),
.page-context :slotted(.task-toolbar) {
  margin-top: 10px;
  margin-bottom: 0;
}

.page-context :slotted(.task-tabs) {
  margin: 10px 0 0;
}
.page-context {
  position: sticky;
  top: 0;
  z-index: 30;
  align-self: start;
  isolation: isolate;
  padding: 10px 0 12px;
  background: #fff;
}

@media (max-width: 720px) {
  .page-context :slotted(.page-heading),
.page-context :slotted(.dashboard-heading) {
  margin-top: 0;
  margin-bottom: 0;
}

.page-context :slotted(.filter-bar),
.page-context :slotted(.task-toolbar) {
  margin-top: 10px;
  margin-bottom: 0;
}

.page-context :slotted(.task-tabs) {
  margin: 10px 0 0;
}
.page-context { padding: 8px 0 10px; }
}

</style>

<style>
.page-context .page-heading h1,
.page-context .dashboard-heading h1 { display: none; }
</style>
