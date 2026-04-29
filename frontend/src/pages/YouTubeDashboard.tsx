import { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuthStore } from "../store/authStore";
import { getYouTubeSessions, createYouTubeSession, deleteYouTubeSession } from "../api/youtubeApi";
import type { YouTubeSession } from "../types";

function isYouTubeUrl(url: string): boolean {
  return url.includes("youtube.com") || url.includes("youtu.be");
}

function StatusBadge({ status }: { status: YouTubeSession["status"] }) {
  if (status === "ready") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium bg-green-500/10 text-green-400 border border-green-500/20">
        <span className="w-1.5 h-1.5 rounded-full bg-green-400" />
        Ready
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium bg-yellow-500/10 text-yellow-400 border border-yellow-500/20">
        <svg className="w-3 h-3 animate-spin" viewBox="0 0 24 24" fill="none">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
        </svg>
        Processing
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium bg-red-500/10 text-red-400 border border-red-500/20">
      <span className="w-1.5 h-1.5 rounded-full bg-red-400" />
      Failed
    </span>
  );
}

export default function YouTubeDashboard() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const clearUser = useAuthStore((s) => s.clearUser);

  const [sessions, setSessions] = useState<YouTubeSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [urlInput, setUrlInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [urlError, setUrlError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    getYouTubeSessions()
      .then(setSessions)
      .catch(() => setError("Could not load sessions. Please try again."))
      .finally(() => setLoading(false));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = urlInput.trim();

    if (!isYouTubeUrl(trimmed)) {
      setUrlError("Please enter a valid YouTube URL.");
      return;
    }

    setUrlError(null);
    setSubmitting(true);
    try {
      const session = await createYouTubeSession({ url: trimmed });
      navigate(`/youtube/${session.id}`);
    } catch {
      setUrlError("Could not create session. Check the URL and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id: string, e: React.MouseEvent) {
    e.stopPropagation();
    setDeletingId(id);
    try {
      await deleteYouTubeSession(id);
      setSessions((prev) => prev.filter((s) => s.id !== id));
    } catch {
      // keep session in list if delete fails
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-red-600 flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 24 24">
              <path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-2.75 12.66 12.66 0 0 0-8.45 0A4.83 4.83 0 0 1 3.6 6.69 46.58 46.58 0 0 0 3 12a46.58 46.58 0 0 0 .6 5.31 4.83 4.83 0 0 1 3.77 2.75 12.66 12.66 0 0 0 8.45 0 4.83 4.83 0 0 1 3.77-2.75A46.58 46.58 0 0 0 21 12a46.58 46.58 0 0 0-.41-5.31zM9.75 15.02V8.98L15.5 12z" />
            </svg>
          </div>
          <span className="font-semibold text-lg">YouTube Sessions</span>
        </div>
        <div className="flex items-center gap-4">
          <Link to="/dashboard" className="text-sm text-gray-400 hover:text-white transition-colors">
            Courses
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
        <h1 className="text-2xl font-bold mb-2">Learn from YouTube</h1>
        <p className="text-gray-400 text-sm mb-8">
          Paste a YouTube URL to chat with an AI tutor grounded in that video's content.
        </p>

        {/* URL input form */}
        <form onSubmit={handleSubmit} className="mb-10">
          <div className="flex gap-3">
            <input
              type="url"
              value={urlInput}
              onChange={(e) => { setUrlInput(e.target.value); setUrlError(null); }}
              placeholder="https://www.youtube.com/watch?v=..."
              className="flex-1 px-4 py-3 rounded-xl bg-gray-900 border border-gray-700 text-white placeholder-gray-500
                focus:outline-none focus:ring-2 focus:ring-red-500 focus:border-transparent text-sm"
            />
            <button
              type="submit"
              disabled={submitting || !urlInput.trim()}
              className="px-5 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white text-sm font-medium
                transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
            >
              {submitting ? (
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                </svg>
              ) : (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </svg>
              )}
              Add Video
            </button>
          </div>
          {urlError && (
            <p className="mt-2 text-sm text-red-400">{urlError}</p>
          )}
        </form>

        {/* Session list */}
        {loading && (
          <div className="flex items-center gap-2 text-gray-400">
            <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
            </svg>
            Loading sessions...
          </div>
        )}

        {error && (
          <div className="px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            {error}
          </div>
        )}

        {!loading && !error && sessions.length === 0 && (
          <div className="text-center py-20 text-gray-500">
            <svg className="w-12 h-12 mx-auto mb-3 text-gray-700" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                d="M15 10l4.553-2.069A1 1 0 0121 8.882v6.236a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"
              />
            </svg>
            <p>No YouTube sessions yet.</p>
            <p className="text-sm mt-1">Paste a video URL above to get started.</p>
          </div>
        )}

        <div className="space-y-3">
          {sessions.map((session) => (
            <div
              key={session.id}
              onClick={() => navigate(`/youtube/${session.id}`)}
              className="group bg-gray-900 border border-gray-800 rounded-xl px-5 py-4 flex items-center gap-4
                hover:border-red-500/40 transition-colors cursor-pointer"
            >
              {/* YouTube thumbnail */}
              <img
                src={`https://img.youtube.com/vi/${session.video_id}/mqdefault.jpg`}
                alt=""
                className="w-24 h-14 rounded-lg object-cover flex-shrink-0 bg-gray-800"
              />

              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-white truncate">
                  {session.title || session.youtube_url}
                </p>
                <p className="text-xs text-gray-500 mt-0.5 truncate">{session.youtube_url}</p>
                <div className="mt-1.5">
                  <StatusBadge status={session.status} />
                </div>
              </div>

              <button
                onClick={(e) => handleDelete(session.id, e)}
                disabled={deletingId === session.id}
                className="flex-shrink-0 p-2 rounded-lg text-gray-600 hover:text-red-400 hover:bg-red-500/10
                  transition-colors disabled:opacity-50 opacity-0 group-hover:opacity-100"
                title="Delete session"
              >
                {deletingId === session.id ? (
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                ) : (
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                      d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                    />
                  </svg>
                )}
              </button>

              <svg className="w-4 h-4 text-gray-600 group-hover:text-gray-400 flex-shrink-0 transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
