<script setup lang="ts">
import {
  AlertCircle,
  CheckCircle2,
  Info,
  TriangleAlert,
  X,
} from "lucide-vue-next";
import { useI18n } from "vue-i18n";
import type { ToastItem } from "@/types";

defineProps<{
  toasts: ToastItem[];
}>();

defineEmits<{
  dismiss: [id: string];
}>();

const { t } = useI18n();

function toneClass(tone?: ToastItem["tone"]) {
  if (tone === "success") {
    return "border-(--success)/35 bg-(--panel-elevated) text-(--text-primary)";
  }
  if (tone === "warning") {
    return "border-(--warning)/35 bg-(--panel-elevated) text-(--text-primary)";
  }
  if (tone === "danger") {
    return "border-(--danger)/35 bg-(--panel-elevated) text-(--text-primary)";
  }
  return "border-(--accent)/35 bg-(--panel-elevated) text-(--text-primary)";
}

function iconClass(tone?: ToastItem["tone"]) {
  if (tone === "success") return "text-(--success)";
  if (tone === "warning") return "text-(--warning)";
  if (tone === "danger") return "text-(--danger)";
  return "text-(--accent)";
}

function toneLabel(tone?: ToastItem["tone"]) {
  if (tone === "success") return t("toast.success");
  if (tone === "warning") return t("toast.warning");
  if (tone === "danger") return t("toast.danger");
  return t("toast.info");
}
</script>

<template>
  <teleport to="body">
    <div
      class="pointer-events-none fixed right-3 top-3 z-60 flex w-full max-w-sm flex-col gap-2"
    >
      <div
        v-for="toast in toasts"
        :key="toast.id"
        class="pointer-events-auto rounded-md border px-3 py-3 shadow-(--shadow-elevated)"
        :class="toneClass(toast.tone)"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-start gap-3">
            <div
              class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-(--panel-muted)"
              :class="iconClass(toast.tone)"
            >
              <CheckCircle2 v-if="toast.tone === 'success'" class="h-4 w-4" />
              <TriangleAlert
                v-else-if="toast.tone === 'warning'"
                class="h-4 w-4"
              />
              <AlertCircle
                v-else-if="toast.tone === 'danger'"
                class="h-4 w-4"
              />
              <Info v-else class="h-4 w-4" />
            </div>
            <div class="space-y-1">
              <p
                class="text-[11px] font-semibold uppercase tracking-[0.12em] text-(--text-muted)"
              >
                {{ toneLabel(toast.tone) }}
              </p>
              <p class="text-sm font-semibold text-(--text-primary)">
                {{ toast.title }}
              </p>
              <p
                v-if="toast.description"
                class="text-sm text-(--text-secondary)"
              >
                {{ toast.description }}
              </p>
            </div>
          </div>
          <button
            class="flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center rounded-md border border-transparent text-(--text-muted) transition hover:border-(--border-color) hover:bg-(--panel-muted) hover:text-(--text-primary)"
            :aria-label="t('toast.close')"
            @click="$emit('dismiss', toast.id)"
          >
            <X class="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  </teleport>
</template>
