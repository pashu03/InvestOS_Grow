"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface UIState {
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  setSidebar: (v: boolean) => void;
  mobileNavOpen: boolean;
  setMobileNav: (v: boolean) => void;
  range: string;
  setRange: (r: string) => void;
  commandOpen: boolean;
  setCommandOpen: (v: boolean) => void;
}

export const useUI = create<UIState>()(
  persist(
    (set) => ({
      sidebarCollapsed: false,
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
      setSidebar: (v) => set({ sidebarCollapsed: v }),
      mobileNavOpen: false,
      setMobileNav: (v) => set({ mobileNavOpen: v }),
      range: "1Y",
      setRange: (r) => set({ range: r }),
      commandOpen: false,
      setCommandOpen: (v) => set({ commandOpen: v }),
    }),
    { name: "investos-ui", partialize: (s) => ({ sidebarCollapsed: s.sidebarCollapsed, range: s.range }) },
  ),
);
