// src/components/ProtectedRoute.tsx
import { Navigate, Outlet } from "react-router-dom";
import { useAuthStore } from "../store/authStore";
import type { AuthUser } from "../types";

interface ProtectedRouteProps {
  allowedRoles: AuthUser["role"][];
}

/**
 * Wraps any route that requires authentication.
 *
 * While isLoading is true (app is verifying the stored token with /auth/me),
 * we render nothing — this prevents a flash of the login page for valid sessions.
 *
 * Usage in App.tsx:
 *   <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
 *     <Route path="/admin/courses" element={<AdminDashboard />} />
 *   </Route>
 */
export default function ProtectedRoute({ allowedRoles }: ProtectedRouteProps) {
  const { user, isLoading } = useAuthStore();

  // Still checking token validity — render nothing to avoid flicker
  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-gray-950">
        <div className="w-8 h-8 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  // Not logged in at all
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // Logged in but wrong role
  if (!allowedRoles.includes(user.role)) {
    return <Navigate to="/login" replace />;
  }

  // All good — render the child route
  return <Outlet />;
}