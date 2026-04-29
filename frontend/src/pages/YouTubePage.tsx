import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { useChatStore } from "../store/chatStore";
import { getYouTubeSessionById } from "../api/youtubeApi";
import { getYouTubeChatHistory } from "../api/chatApi";
import { generateYouTubeQuiz, submitYouTubeQuiz } from "../api/quizApi";
import { ChatSocket } from "../api/chatSocket";
import type { YouTubeSession } from "../types";
import ChatInterface from "../components/ChatInterface";
import QuizPanel from "../components/QuizPanel";

export default function YouTubePage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const { clearMessages, addMessage } = useChatStore();

  const socketRef = useRef<ChatSocket | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const [session, setSession] = useState<YouTubeSession | null>(null);
  const [socket, setSocket] = useState<ChatSocket | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [status, setStatus] = useState<YouTubeSession["status"]>("processing");
  const [rightPanel, setRightPanel] = useState<"chat" | "quiz">("chat");

  useEffect(() => {
    if (!sessionId || !user) return;
    let cancelled = false;

    clearMessages();

    async function init() {
      try {
        const s = await getYouTubeSessionById(sessionId!);
        if (cancelled) return;
        setSession(s);
        setStatus(s.status);

        if (s.status === "failed") { setIsLoading(false); return; }
        if (s.status !== "ready") { setIsLoading(false); startPolling(); return; }
        await connectSession(s);
      } catch {
        if (!cancelled) setFetchError("Could not load this session.");
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    function startPolling() {
      pollRef.current = setInterval(async () => {
        try {
          const s = await getYouTubeSessionById(sessionId!);
          if (cancelled) return;
          setSession(s);
          setStatus(s.status);

          if (s.status === "failed") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            return;
          }

          if (s.status === "ready") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setIsLoading(true);
            await connectSession(s);
            if (!cancelled) setIsLoading(false);
          }
        } catch {
          // keep polling
        }
      }, 10_000);
    }

    async function connectSession(s: YouTubeSession) {
      try {
        const history = await getYouTubeChatHistory(s.id);
        if (cancelled) return;
        for (const entry of history) {
          addMessage({
            id: crypto.randomUUID(),
            role: entry.sender,
            text: entry.message_content,
            timestamp: entry.timestamp ? new Date(entry.timestamp) : new Date(),
          });
        }
      } catch {
        if (!cancelled) toast("Could not load previous chat history.", { icon: "ℹ️", duration: 3000 });
      }
      if (cancelled) return;
      const ws = new ChatSocket(s.id, user!.token, `/youtube/ws/${s.id}`);
      socketRef.current = ws;
      setSocket(ws);
      ws.connect();
    }

    init();

    return () => {
      cancelled = true;
      socketRef.current?.disconnect();
      socketRef.current = null;
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      clearMessages();
    };
  }, [sessionId, user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // ── Loading ────────────────────────────────────────────
  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <svg className="animate-spin h-8 w-8 text-red-500" viewBox="0 0 24 24" fill="none">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
          </svg>
          <p className="text-gray-400 text-sm">Loading session…</p>
        </div>
      </div>
    );
  }

  // ── Failed ────────────────────────────────────────────
  if (status === "failed") {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center px-4">
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full text-center">
          <div className="w-12 h-12 rounded-2xl bg-red-500/10 flex items-center justify-center mx-auto mb-4">
            <svg className="w-6 h-6 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
              />
            </svg>
          </div>
          <h2 className="text-white font-semibold mb-2">Transcript Unavailable</h2>
          <p className="text-gray-400 text-sm mb-6">
            Could not fetch or transcribe this video. It may be private, unavailable, or too long for processing.
          </p>
          <Link
            to="/youtube"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600
              hover:bg-red-500 text-white text-sm font-medium transition-colors"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to YouTube Sessions
          </Link>
        </div>
      </div>
    );
  }

  // ── Processing (still indexing) ────────────────────────
  if (status === "processing") {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center px-4">
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full text-center">
          <div className="w-12 h-12 rounded-2xl bg-yellow-500/10 flex items-center justify-center mx-auto mb-4">
            <svg className="w-6 h-6 text-yellow-400 animate-spin" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
            </svg>
          </div>
          <h2 className="text-white font-semibold mb-2">Indexing Video</h2>
          <p className="text-gray-400 text-sm mb-2">
            Fetching and indexing the transcript for this YouTube video.
            This page will automatically update when ready.
          </p>
          <p className="text-gray-600 text-xs">Checking every 10 seconds…</p>
          {session?.title && (
            <p className="mt-4 text-sm text-gray-500 truncate px-4">{session.title}</p>
          )}
        </div>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────
  if (fetchError || !session) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center px-4">
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full text-center">
          <h2 className="text-white font-semibold mb-2">Session Not Found</h2>
          <p className="text-gray-400 text-sm mb-6">{fetchError}</p>
          <Link to="/youtube"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600
              hover:bg-red-500 text-white text-sm font-medium transition-colors"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to YouTube Sessions
          </Link>
        </div>
      </div>
    );
  }

  // ── Main classroom view ────────────────────────────────
  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden">

      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="flex items-center gap-2 flex-shrink-0">
          <div className="w-7 h-7 rounded-lg bg-red-600 flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 24 24">
              <path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-2.75 12.66 12.66 0 0 0-8.45 0A4.83 4.83 0 0 1 3.6 6.69 46.58 46.58 0 0 0 3 12a46.58 46.58 0 0 0 .6 5.31 4.83 4.83 0 0 1 3.77 2.75 12.66 12.66 0 0 0 8.45 0 4.83 4.83 0 0 1 3.77-2.75A46.58 46.58 0 0 0 21 12a46.58 46.58 0 0 0-.41-5.31zM9.75 15.02V8.98L15.5 12z" />
            </svg>
          </div>
          <span className="text-sm font-semibold text-white">YouTube</span>
        </div>

        <div className="h-4 w-px bg-gray-700 flex-shrink-0" />

        <span className="text-sm text-gray-400 truncate min-w-0">
          {session.title || session.youtube_url}
        </span>

        <Link
          to="/youtube"
          className="ml-auto flex-shrink-0 text-xs text-gray-500 hover:text-gray-300
            transition-colors flex items-center gap-1"
        >
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          YouTube Sessions
        </Link>
      </header>

      {/* Split-screen body */}
      <div className="flex flex-1 overflow-hidden flex-col md:flex-row">

        {/* Video panel */}
        <div className="w-full md:w-3/5 flex-shrink-0 bg-black flex items-center justify-center">
          <iframe
            src={`https://www.youtube.com/embed/${session.video_id}`}
            title={session.title ?? "YouTube video"}
            className="w-full h-full"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            allowFullScreen
          />
        </div>

        {/* Right panel — Chat / Quiz */}
        <div className="w-full md:w-2/5 flex flex-col overflow-hidden border-t md:border-t-0 md:border-l border-gray-800">
          {/* Tab bar */}
          <div className="flex-shrink-0 flex border-b border-gray-800">
            {(["chat", "quiz"] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setRightPanel(tab)}
                className={`flex-1 py-2.5 text-xs font-medium capitalize transition-colors
                  ${rightPanel === tab
                    ? "text-white border-b-2 border-red-500"
                    : "text-gray-500 hover:text-gray-300"
                  }`}
              >
                {tab}
              </button>
            ))}
          </div>

          {rightPanel === "chat" ? (
            <ChatInterface socket={socket} videoTimestamp={0} sessionId={session.id} />
          ) : (
            <QuizPanel
              sessionId={session.id}
              generateFn={generateYouTubeQuiz}
              submitFn={submitYouTubeQuiz}
            />
          )}
        </div>
      </div>
    </div>
  );
}
