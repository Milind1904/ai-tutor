// src/App.tsx
import { useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { useAuthStore } from "./store/authStore";
import { getMe } from "./api/authApi";
import ProtectedRoute from "./components/ProtectedRoute";

// Pages (we'll build these next — import now so routing is complete)
import LoginPage from "./pages/LoginPage";
import ClassroomPage from "./pages/ClassroomPage";
import AdminDashboard from "./pages/AdminDashboard";
import AdminAnalytics from "./pages/AdminAnalytics";

export default function App() {
  const { setUser, clearUser, setLoading } = useAuthStore();

  // ───────────────────────────────────────────────────────────
  // On every app load, check if we have a stored token and
  // re-validate it with the server via GET /auth/me.
  // This is what makes "remember me" work securely.
  // ───────────────────────────────────────────────────────────
  useEffect(() => {
    const token = localStorage.getItem("access_token");

    if (!token) {
      // No token stored — go straight to login
      setLoading(false);
      return;
    }

    getMe()
      .then((meData) => {
        setUser({
          id: meData.id,
          email: meData.email,
          role: meData.role,
          token,
        });
      })
      .catch(() => {
        // Token is expired or invalid — clean up and force login
        clearUser();
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        {/* Public */}
        <Route path="/login" element={<LoginPage />} />

        {/* Trainee routes */}
        <Route element={<ProtectedRoute allowedRoles={["trainee"]} />}>
          <Route path="/dashboard" element={<Navigate to="/login" replace />} />
          <Route path="/classroom/:sessionId" element={<ClassroomPage />} />
        </Route>

        {/* Admin routes */}
        <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
          <Route path="/admin/courses" element={<AdminDashboard />} />
          <Route path="/admin/analytics" element={<AdminAnalytics />} />
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

// ## 🔐 Security Note #2 — Why `ProtectedRoute` Uses `isLoading`

// Without the `isLoading` guard, here's what happens on page refresh:
// 1. User refreshes /admin/courses
// 2. Zustand initializes with user: null (memory cleared)
// 3. ProtectedRoute sees null → redirects to /login  ← WRONG FLASH
// 4. getMe() resolves → user is valid → but they're already on /login