import { create } from "zustand";
import type { AuthUser } from "../types";

interface AuthState {
  user: AuthUser | null;
  isLoading: boolean; // true while /auth/me is in-flight on app load
  setUser: (user: AuthUser) => void;
  clearUser: () => void;
  setLoading: (loading: boolean) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isLoading: true, // Starts true — app must verify session before rendering
  setUser: (user) => set({ user }),
  clearUser: () => {
    localStorage.removeItem("access_token");
    set({ user: null });
  },
  setLoading: (loading) => set({ isLoading: loading }),
}));