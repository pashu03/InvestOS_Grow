"use client";

import { create } from "zustand";
import { api } from "@/lib/api";
import type { PublicConfig, User } from "@/lib/types";

interface AuthState {
  user: User | null;
  config: PublicConfig | null;
  status: "idle" | "loading" | "authenticated" | "anonymous";
  bootstrap: () => Promise<void>;
  setUser: (u: User | null) => void;
  logout: () => Promise<void>;
}

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  config: null,
  status: "idle",
  bootstrap: async () => {
    if (get().status === "loading") return;
    set({ status: "loading" });
    // The csrf cookie is the only readable one; without it there is no session to probe,
    // which avoids a noisy 401 round-trip on the public auth pages.
    const hasSessionHint = typeof document !== "undefined" && /(?:^|; )investos_csrf=/.test(document.cookie);
    const [cfg, me] = await Promise.all([
      api<PublicConfig>("/config").catch(() => null),
      hasSessionHint ? api<User>("/auth/me", { retry: true }).catch(() => null) : Promise.resolve(null),
    ]);
    set({ config: cfg, user: me, status: me ? "authenticated" : "anonymous" });
  },
  setUser: (u) => set({ user: u, status: u ? "authenticated" : "anonymous" }),
  logout: async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      set({ user: null, status: "anonymous" });
    }
  },
}));
