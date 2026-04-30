import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import {
  getCourses,
  createCourse,
  getSessionsByCourse,
  createSession,
  deleteSession,
  updateCourse,
  uploadVideo,
} from "../api/courseApi";
import type { Course, Session, SessionMode, UpdateCoursePayload } from "../types";
import DocumentUpload from "../components/DocumentUpload";

// ── Types ──────────────────────────────────────────────────────────

interface CourseWithSessions extends Course {
  sessions: Session[];
  loadingSessions: boolean;
}

const SESSION_MODES: SessionMode[] = ["classic", "continuous", "interactive"];
const DEFAULT_MODES: SessionMode[] = ["classic"];

// ── Component ──────────────────────────────────────────────────────

export default function AdminDashboard() {
  const navigate = useNavigate();
  const clearUser = useAuthStore((s) => s.clearUser);

  const [courses, setCourses] = useState<CourseWithSessions[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // New course form
  const [showNewCourse, setShowNewCourse] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [creating, setCreating] = useState(false);

  // Upload state
  const [uploadingFor, setUploadingFor] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const uploadCourseIdRef = useRef<string | null>(null);

  // Delete state: set of session IDs currently being deleted
  const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());

  // Polling: interval ref, keyed per courseId → intervalId
  const pollIntervalsRef = useRef<Map<string, ReturnType<typeof setInterval>>>(new Map());

  useEffect(() => {
    load();
    const intervals = pollIntervalsRef.current;
    return () => {
      intervals.forEach((id) => clearInterval(id));
    };
  }, []);

  // Start/stop polling whenever courses state changes
  useEffect(() => {
    courses.forEach((course) => {
      const hasProcessing = course.sessions.some((s) => !s.transcript_text_id);
      const alreadyPolling = pollIntervalsRef.current.has(course.id);

      if (hasProcessing && !alreadyPolling) {
        const intervalId = setInterval(() => refreshCourseSessions(course.id), 5000);
        pollIntervalsRef.current.set(course.id, intervalId);
      } else if (!hasProcessing && alreadyPolling) {
        clearInterval(pollIntervalsRef.current.get(course.id)!);
        pollIntervalsRef.current.delete(course.id);
      }
    });
  }, [courses]);

  async function refreshCourseSessions(courseId: string) {
    try {
      const sessions = await getSessionsByCourse(courseId);
      setCourses((prev) =>
        prev.map((c) => (c.id === courseId ? { ...c, sessions } : c))
      );
    } catch {
      // silent — polling, not critical
    }
  }

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await getCourses();
      const withSessions: CourseWithSessions[] = data.map((c) => ({
        ...c,
        sessions: [],
        loadingSessions: true,
      }));
      setCourses(withSessions);

      await Promise.all(
        withSessions.map(async (course) => {
          try {
            const sessions = await getSessionsByCourse(course.id);
            setCourses((prev) =>
              prev.map((c) =>
                c.id === course.id ? { ...c, sessions, loadingSessions: false } : c
              )
            );
          } catch {
            setCourses((prev) =>
              prev.map((c) =>
                c.id === course.id ? { ...c, loadingSessions: false } : c
              )
            );
          }
        })
      );
    } catch {
      setError("Could not load courses.");
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateCourse(e: React.FormEvent) {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setCreating(true);
    try {
      const course = await createCourse({ title: newTitle.trim(), description: newDesc.trim() });
      setCourses((prev) => [...prev, { ...course, sessions: [], loadingSessions: false }]);
      setNewTitle("");
      setNewDesc("");
      setShowNewCourse(false);
    } catch {
      toast.error("Failed to create course.");
    } finally {
      setCreating(false);
    }
  }

  function triggerUpload(courseId: string) {
    uploadCourseIdRef.current = courseId;
    fileInputRef.current?.click();
  }

  async function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    const courseId = uploadCourseIdRef.current;
    if (!file || !courseId) return;
    e.target.value = "";

    setUploadingFor(courseId);
    setUploadProgress(0);

    try {
      const result = await uploadVideo(file, setUploadProgress);
      const title = file.name.replace(/\.[^/.]+$/, ""); // filename without extension
      const session = await createSession(courseId, result.video_s3_key, title);
      setCourses((prev) =>
        prev.map((c) =>
          c.id === courseId ? { ...c, sessions: [...c.sessions, session] } : c
        )
      );
      toast.success("Video uploaded. AI is processing in background…");
    } catch {
      toast.error("Upload failed. Please try again.");
    } finally {
      setUploadingFor(null);
      setUploadProgress(0);
    }
  }

  async function handleDeleteSession(courseId: string, sessionId: string, index: number) {
    if (!window.confirm(`Delete Session ${index + 1}? This cannot be undone.`)) return;

    setDeletingIds((prev) => new Set(prev).add(sessionId));
    try {
      await deleteSession(sessionId);
      setCourses((prev) =>
        prev.map((c) =>
          c.id === courseId
            ? { ...c, sessions: c.sessions.filter((s) => s.id !== sessionId) }
            : c
        )
      );
      toast.success("Session deleted.");
    } catch {
      toast.error("Could not delete session.");
    } finally {
      setDeletingIds((prev) => {
        const next = new Set(prev);
        next.delete(sessionId);
        return next;
      });
    }
  }

  async function saveCoursePatch(course: CourseWithSessions, patch: UpdateCoursePayload) {
    try {
      const updated = await updateCourse(course.id, patch);
      setCourses((prev) =>
        prev.map((c) => (c.id === course.id ? { ...c, ...updated } : c))
      );
    } catch {
      toast.error("Could not update course.");
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="video/*"
        className="hidden"
        onChange={handleFileSelected}
      />

      {/* Header */}
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <span className="font-semibold text-lg">AI Tutor</span>
          <span className="text-xs bg-indigo-600/20 text-indigo-400 px-2 py-0.5 rounded-full">Admin</span>
        </div>
        <div className="flex items-center gap-4">
          <button
            onClick={() => navigate("/admin/analytics")}
            className="text-sm text-gray-400 hover:text-white transition-colors"
          >
            Analytics
          </button>
          <button
            onClick={() => { clearUser(); navigate("/login", { replace: true }); }}
            className="text-sm text-gray-400 hover:text-white transition-colors"
          >
            Sign out
          </button>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-10">
        {/* Page title + new course button */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold">Courses</h1>
            <p className="text-gray-400 text-sm mt-1">
              Create courses and upload lecture videos for trainees.
            </p>
          </div>
          <button
            onClick={() => setShowNewCourse((v) => !v)}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600
              hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            New Course
          </button>
        </div>

        {/* New course form */}
        {showNewCourse && (
          <form
            onSubmit={handleCreateCourse}
            className="mb-8 bg-gray-900 border border-gray-700 rounded-xl p-6 space-y-4"
          >
            <h2 className="text-sm font-semibold text-gray-300">New Course</h2>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Title</label>
              <input
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="e.g. Introduction to Machine Learning"
                required
                className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-700
                  text-white text-sm placeholder-gray-500 focus:outline-none focus:ring-2
                  focus:ring-indigo-500 focus:border-transparent"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Description (optional)</label>
              <textarea
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder="Brief description of what this course covers."
                rows={2}
                className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-700
                  text-white text-sm placeholder-gray-500 focus:outline-none focus:ring-2
                  focus:ring-indigo-500 focus:border-transparent resize-none"
              />
            </div>
            <div className="flex gap-3">
              <button
                type="submit"
                disabled={creating}
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500
                  disabled:opacity-50 text-white text-sm font-medium transition-colors"
              >
                {creating ? "Creating…" : "Create Course"}
              </button>
              <button
                type="button"
                onClick={() => { setShowNewCourse(false); setNewTitle(""); setNewDesc(""); }}
                className="px-4 py-2 rounded-lg bg-gray-800 hover:bg-gray-700
                  text-gray-300 text-sm transition-colors"
              >
                Cancel
              </button>
            </div>
          </form>
        )}

        {/* States */}
        {loading && (
          <div className="flex items-center gap-2 text-gray-400 text-sm">
            <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
            </svg>
            Loading…
          </div>
        )}

        {error && (
          <div className="px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            {error}
          </div>
        )}

        {!loading && !error && courses.length === 0 && !showNewCourse && (
          <div className="text-center py-20 text-gray-500">
            <p>No courses yet.</p>
            <p className="text-sm mt-1">Click "New Course" to get started.</p>
          </div>
        )}

        {/* Course list */}
        <div className="space-y-6">
          {courses.map((course) => (
            <div key={course.id} className="bg-gray-900 border border-gray-800 rounded-xl p-6">
              {/* Course header */}
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h2 className="font-semibold text-white">{course.title}</h2>
                  {course.description && (
                    <p className="text-gray-400 text-sm mt-0.5">{course.description}</p>
                  )}
                </div>
                <button
                  onClick={() => triggerUpload(course.id)}
                  disabled={uploadingFor === course.id}
                  className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-gray-800
                    hover:bg-gray-700 border border-gray-700 text-sm text-gray-300
                    hover:text-white transition-colors disabled:opacity-50 shrink-0 ml-4"
                >
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                      d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                  </svg>
                  Upload Video
                </button>
              </div>

              {/* enabled_modes toggles */}
              <div className="flex flex-wrap gap-1 mb-4">
                {SESSION_MODES.map((mode) => {
                  const isEnabled = (course.enabled_modes ?? DEFAULT_MODES).includes(mode);
                  return (
                    <button
                      key={mode}
                      onClick={async () => {
                        const current = course.enabled_modes ?? DEFAULT_MODES;
                        const next = isEnabled
                          ? current.filter((m) => m !== mode)
                          : [...current, mode];
                        if (next.length === 0) return;
                        await saveCoursePatch(course, { enabled_modes: next });
                      }}
                      className={`text-xs px-2 py-0.5 rounded-full border transition-colors capitalize ${
                        isEnabled
                          ? "bg-indigo-600/20 border-indigo-500 text-indigo-300"
                          : "border-gray-700 text-gray-500 hover:border-gray-500"
                      }`}
                    >
                      {mode}
                    </button>
                  );
                })}
              </div>

              {(course.enabled_modes ?? DEFAULT_MODES).some((mode) => mode === "continuous" || mode === "interactive") && (
                <div className="mb-4 grid gap-3 rounded-lg border border-gray-800 bg-gray-950/50 p-4">
                  <div className="grid gap-3 md:grid-cols-3">
                    <label className="block">
                      <span className="block text-xs text-gray-400 mb-1">Target minutes</span>
                      <input
                        type="number"
                        min={1}
                        defaultValue={course.target_duration_mins ?? 15}
                        onBlur={(e) => {
                          const value = e.currentTarget.value.trim();
                          if (!value) return;
                          saveCoursePatch(course, { target_duration_mins: Number(value) });
                        }}
                        className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-700
                          text-white text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      />
                    </label>

                    <label className="flex items-center gap-2 text-sm text-gray-300 md:mt-6">
                      <input
                        type="checkbox"
                        checked={course.qa_enabled ?? true}
                        onChange={(e) => saveCoursePatch(course, { qa_enabled: e.currentTarget.checked })}
                        className="h-4 w-4 rounded border-gray-600 bg-gray-800 text-indigo-600"
                      />
                      Q&A
                    </label>

                    <label className="flex items-center gap-2 text-sm text-gray-300 md:mt-6">
                      <input
                        type="checkbox"
                        checked={course.quiz_enabled ?? true}
                        onChange={(e) => saveCoursePatch(course, { quiz_enabled: e.currentTarget.checked })}
                        className="h-4 w-4 rounded border-gray-600 bg-gray-800 text-indigo-600"
                      />
                      Quiz
                    </label>
                  </div>

                  <label className="block">
                    <span className="block text-xs text-gray-400 mb-1">Admin instructions</span>
                    <textarea
                      key={`${course.id}-${course.admin_instructions ?? ""}`}
                      defaultValue={course.admin_instructions ?? ""}
                      rows={3}
                      onBlur={(e) => saveCoursePatch(course, { admin_instructions: e.currentTarget.value })}
                      className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-700
                        text-white text-sm placeholder-gray-500 focus:outline-none focus:ring-2
                        focus:ring-indigo-500 focus:border-transparent resize-none"
                    />
                  </label>
                </div>
              )}

              {/* Upload progress */}
              {uploadingFor === course.id && (
                <div className="mb-4">
                  <div className="flex items-center justify-between text-xs text-gray-400 mb-1">
                    <span>
                      {uploadProgress < 100 ? `Uploading… ${uploadProgress}%` : "Processing…"}
                    </span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-indigo-500 rounded-full transition-all duration-200"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                  {uploadProgress === 100 && (
                    <p className="text-xs text-gray-500 mt-1">
                      AI is transcribing and indexing the video in the background…
                    </p>
                  )}
                </div>
              )}

              {/* Sessions */}
              {course.loadingSessions ? (
                <p className="text-xs text-gray-600">Loading sessions…</p>
              ) : course.sessions.length === 0 ? (
                <p className="text-xs text-gray-600">
                  No sessions yet — upload a video to add one.
                </p>
              ) : (
                <div className="space-y-2">
                  {course.sessions.map((session, i) => (
                    <div
                      key={session.id}
                      className="flex items-center gap-3 px-3 py-2.5 rounded-lg
                        bg-gray-800 border border-gray-700"
                    >
                      <div className="w-6 h-6 rounded-full bg-indigo-600/20 text-indigo-400
                        flex items-center justify-center text-xs font-medium shrink-0">
                        {i + 1}
                      </div>
                      <span className="text-sm text-white flex-1">{session.title || `Session ${i + 1}`}</span>
                      <span className="text-xs text-gray-500 font-mono truncate max-w-48">
                        {session.video_s3_key}
                      </span>

                      {/* Status badge */}
                      {session.transcript_text_id ? (
                        <span className="text-xs text-green-400 bg-green-400/10 px-2 py-0.5 rounded-full shrink-0">
                          Ready
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded-full shrink-0">
                          <svg className="w-3 h-3 animate-spin" viewBox="0 0 24 24" fill="none">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                          </svg>
                          Processing
                        </span>
                      )}

                      {/* Delete button */}
                      <button
                        onClick={() => handleDeleteSession(course.id, session.id, i)}
                        disabled={deletingIds.has(session.id)}
                        title="Delete session"
                        className="shrink-0 p-1 rounded text-gray-600 hover:text-red-400
                          hover:bg-red-400/10 transition-colors disabled:opacity-40"
                      >
                        {deletingIds.has(session.id) ? (
                          <svg className="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                          </svg>
                        ) : (
                          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                              d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                          </svg>
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {/* Course documents */}
              <div className="mt-4 pt-4 border-t border-gray-800">
                <h4 className="text-xs text-gray-500 uppercase tracking-wide mb-2">Course Documents</h4>
                <DocumentUpload courseId={course.id} />
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
