
import { create } from "zustand";
import type { AuthUser } from "../types";

interface AuthState {
  user: AuthUser | null;
  isLoading: boolean;
  setUser: (user: AuthUser) => void;
  clearUser: () => void;
  setLoading: (loading: boolean) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,

  // Starts true — app must verify the stored token with /auth/me
  // before rendering any protected content, preventing route flicker.
  isLoading: true,

  setUser: (user) => set({ user }),

  clearUser: () => {
    localStorage.removeItem("access_token");
    set({ user: null });
  },

  setLoading: (loading) => set({ isLoading: loading }),
}));