export interface CategoryTheme {
  nodeHeader: string; // bg-xxx-100 border-xxx-200 text-xxx-900
  sidebarIndicator: string; // bg-xxx-500
}

const THEMES: Record<string, CategoryTheme> = {
  Connection: {
    nodeHeader: "bg-emerald-100 border-emerald-200 text-emerald-900",
    sidebarIndicator: "bg-emerald-500",
  },
  Continuous: {
    nodeHeader: "bg-violet-100 border-violet-200 text-violet-900",
    sidebarIndicator: "bg-violet-500",
  },
  Discrete: {
    nodeHeader: "bg-amber-100 border-amber-200 text-amber-900",
    sidebarIndicator: "bg-amber-500",
  },
  System: {
    nodeHeader: "bg-slate-200 border-slate-300 text-slate-900",
    sidebarIndicator: "bg-slate-500",
  },
  Physics: {
    nodeHeader: "bg-rose-100 border-rose-200 text-rose-900",
    sidebarIndicator: "bg-rose-500",
  },
  Actuators: {
    nodeHeader: "bg-blue-100 border-blue-200 text-blue-900",
    sidebarIndicator: "bg-blue-500",
  },
  Wind: {
    nodeHeader: "bg-cyan-100 border-cyan-200 text-cyan-900",
    sidebarIndicator: "bg-cyan-500",
  },
};

const DEFAULT_THEME: CategoryTheme = {
  nodeHeader: "bg-slate-100 border-slate-200 text-slate-700",
  sidebarIndicator: "bg-slate-400",
};

export const getCategoryTheme = (category: string = ""): CategoryTheme => {
  if (!category) return DEFAULT_THEME;

  for (const key in THEMES) {
    if (category.includes(key)) {
      return THEMES[key] || DEFAULT_THEME;
    }
  }
  return DEFAULT_THEME;
};
