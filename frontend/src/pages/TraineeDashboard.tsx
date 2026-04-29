import { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuthStore } from "../store/authStore";
import { getCourses, getSessionsByCourse } from "../api/courseApi";
import type { Course, Session } from "../types";

export default function TraineeDashboard() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const clearUser = useAuthStore((s) => s.clearUser);

  const [courses, setCourses] = useState<Course[]>([]);
  const [sessions, setSessions] = useState<Record<string, Session[]>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getCourses()
      .then(async (data) => {
        setCourses(data);
        const sessionMap: Record<string, Session[]> = {};
        await Promise.all(
          data.map(async (course) => {
            try {
              sessionMap[course.id] = await getSessionsByCourse(course.id);
            } catch {
              sessionMap[course.id] = [];
            }
          })
        );
        setSessions(sessionMap);
      })
      .catch(() => setError("Could not load courses. Please try again."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <span className="font-semibold text-lg">AI Tutor</span>
        </div>
        <div className="flex items-center gap-4">
          <Link
            to="/youtube"
            className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <svg className="w-4 h-4 text-red-500" fill="currentColor" viewBox="0 0 24 24">
              <path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-2.75 12.66 12.66 0 0 0-8.45 0A4.83 4.83 0 0 1 3.6 6.69 46.58 46.58 0 0 0 3 12a46.58 46.58 0 0 0 .6 5.31 4.83 4.83 0 0 1 3.77 2.75 12.66 12.66 0 0 0 8.45 0 4.83 4.83 0 0 1 3.77-2.75A46.58 46.58 0 0 0 21 12a46.58 46.58 0 0 0-.41-5.31zM9.75 15.02V8.98L15.5 12z" />
            </svg>
            YouTube
          </Link>
          <span className="text-sm text-gray-400">{user?.email}</span>
          <button
            onClick={() => { clearUser(); navigate("/login", { replace: true }); }}
            className="text-sm text-gray-400 hover:text-white transition-colors"
          >
            Sign out
          </button>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-10">
        <h1 className="text-2xl font-bold mb-2">Your Courses</h1>
        <p className="text-gray-400 text-sm mb-8">Select a session to start learning.</p>

        {loading && (
          <div className="flex items-center gap-2 text-gray-400">
            <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
            </svg>
            Loading courses...
          </div>
        )}

        {error && (
          <div className="px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            {error}
          </div>
        )}

        {!loading && !error && courses.length === 0 && (
          <div className="text-center py-20 text-gray-500">
            <p>No courses available yet.</p>
            <p className="text-sm mt-1">Check back once your admin has uploaded content.</p>
          </div>
        )}

        <div className="space-y-6">
          {courses.map((course) => (
            <div key={course.id} className="bg-gray-900 border border-gray-800 rounded-xl p-6">
              <h2 className="text-lg font-semibold mb-1">{course.title}</h2>
              {course.description && (
                <p className="text-gray-400 text-sm mb-4">{course.description}</p>
              )}

              {(sessions[course.id] ?? []).length === 0 ? (
                <p className="text-xs text-gray-600">No sessions uploaded yet.</p>
              ) : (
                <div className="space-y-2">
                  {sessions[course.id].map((session, i) => (
                    <button
                      key={session.id}
                      onClick={() => navigate(`/classroom/${session.id}`)}
                      className="w-full text-left px-4 py-3 rounded-lg bg-gray-800 hover:bg-gray-700
                        border border-gray-700 hover:border-indigo-500 transition-colors flex items-center gap-3"
                    >
                      <div className="w-7 h-7 rounded-full bg-indigo-600/20 text-indigo-400 flex items-center justify-center text-xs font-medium shrink-0">
                        {i + 1}
                      </div>
                      <span className="text-sm text-white">Session {i + 1}</span>
                      <svg className="w-4 h-4 text-gray-500 ml-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                      </svg>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
