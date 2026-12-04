"use client";

import { create } from "zustand";
import { api, ApiError } from "@/lib/api";
import type { PublicConfig, User } from "@/lib/types";

interface AuthState {
  user: User | null;
  config: PublicConfig | null;
  status: "idle" | "loading" | "authenticated" | "anonymous" | "error";
  error: string | null;
  bootstrap: () => Promise<void>;
  setUser: (u: User | null) => void;
  logout: () => Promise<void>;
}

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  config: null,
  status: "idle",
  error: null,
  bootstrap: async () => {
    if (get().status === "loading") return;
    set({ status: "loading", error: null });
    // /config is public: if it fails, the API itself is unreachable or something else owns the port.
    let cfg: PublicConfig | null = null;
    try {
      cfg = await api<PublicConfig>("/config");
      if (!cfg || typeof cfg !== "object" || !("app_mode" in cfg)) throw new ApiError(0, "Unexpected response from the API; another service may be running on its port.");
    } catch (e) {
      const msg = e instanceof ApiError ? (e.status && e.status !== 0 ? `The API answered ${e.status} for /config; another service may be running on its port.` : e.message) : "Cannot reach the API.";
      set({ status: "error", error: msg, config: null });
      return;
    }
    const hasSessionHint = typeof document !== "undefined" && /(?:^|; )investos_csrf=/.test(document.cookie);
    if (!hasSessionHint) {
      set({ config: cfg, user: null, status: "anonymous" });
      return;
    }
    try {
      const me = await api<User>("/auth/me");
      set({ config: cfg, user: me, status: "authenticated" });
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        // Stale cookies: clear them server-side so the edge middleware stops treating us as signed in.
        await api("/auth/logout", { method: "POST" }).catch(() => undefined);
        set({ config: cfg, user: null, status: "anonymous" });
      } else {
        set({ config: cfg, status: "error", error: e instanceof ApiError ? e.message : "Session check failed." });
      }
    }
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
