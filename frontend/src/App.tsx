// src/App.tsx
import { useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { useAuthStore } from "./store/authStore";
import { getMe } from "./api/authApi";
import ProtectedRoute from "./components/ProtectedRoute";
import ErrorBoundary from "./components/ErrorBoundary";
import LoginPage from "./pages/LoginPage";
import SignUpPage from "./pages/SignUpPage";
import ClassroomPage from "./pages/ClassroomPage";
import AdminDashboard from "./pages/AdminDashboard";
import AdminAnalytics from "./pages/AdminAnalytics";
import TraineeDashboard from "./pages/TraineeDashboard";
import YouTubeDashboard from "./pages/YouTubeDashboard";
import YouTubePage from "./pages/YouTubePage";
import ContinuousSessionPage from "./pages/ContinuousSessionPage";
import InteractiveSessionPage from "./pages/InteractiveSessionPage";

export default function App() {
  const { setUser, clearUser, setLoading } = useAuthStore();

  useEffect(() => {
    const token = localStorage.getItem("access_token");

    if (!token) {
      setLoading(false);
      return;
    }

    // Re-validate persisted token on every app load.
    // If /auth/me throws, the token is expired — wipe it and go to login.
    getMe()
      .then((meData) => {
        setUser({
          id: meData.id,
          email: meData.email,
          role: meData.role,
          token,
        });
      })
      .catch(() => clearUser())
      .finally(() => setLoading(false));
  }, [setUser, clearUser, setLoading]);

  return (
    <BrowserRouter>
      <Routes>
        {/* Public */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignUpPage />} />

        {/* Trainee only */}
        <Route element={<ProtectedRoute allowedRoles={["trainee"]} />}>
          <Route path="/dashboard" element={<TraineeDashboard />} />
          <Route
            path="/classroom/:sessionId"
            element={
              <ErrorBoundary>
                <ClassroomPage />
              </ErrorBoundary>
            }
          />
          <Route path="/youtube" element={<YouTubeDashboard />} />
          <Route
            path="/youtube/:sessionId"
            element={
              <ErrorBoundary>
                <YouTubePage />
              </ErrorBoundary>
            }
          />
          <Route
            path="/session/:sessionId/continuous"
            element={
              <ErrorBoundary>
                <ContinuousSessionPage />
              </ErrorBoundary>
            }
          />
          <Route
            path="/session/:sessionId/interactive"
            element={
              <ErrorBoundary>
                <InteractiveSessionPage />
              </ErrorBoundary>
            }
          />
        </Route>

        {/* Admin only */}
        <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
          <Route
            path="/admin/courses"
            element={
              <ErrorBoundary>
                <AdminDashboard />
              </ErrorBoundary>
            }
          />
          <Route path="/admin/analytics" element={<AdminAnalytics />} />
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  );
}