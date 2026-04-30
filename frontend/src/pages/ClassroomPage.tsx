import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { useChatStore } from "../store/chatStore";
import { getSessionById } from "../api/courseApi";
import { getChatHistory } from "../api/chatApi";
import { ChatSocket } from "../api/chatSocket";
import type { Session } from "../types";
import VideoPlayer from "../components/VideoPlayer";
import ChatInterface from "../components/ChatInterface";
import QuizPanel from "../components/QuizPanel";

/**
 * ClassroomPage — the core trainee experience.
 *
 * Orchestrates:
 *  1. Session fetch via getSessionById(sessionId)
 *  2. WebSocket lifecycle (connect on mount, disconnect on unmount)
 *  3. Video timestamp state passed to ChatInterface for AI context
 *
 * Layout: fixed-height split-screen (60% video / 40% chat).
 * AudioPlayer is rendered at top level (invisible) so it always runs.
 */
export default function ClassroomPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const { clearMessages, addMessage } = useChatStore();

  const socketRef = useRef<ChatSocket | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [socket, setSocket] = useState<ChatSocket | null>(null);
  const [videoTimestamp, setVideoTimestamp] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [rightPanel, setRightPanel] = useState<"chat" | "quiz">("chat");
  const [notReady, setNotReady] = useState(false);

  useEffect(() => {
    if (!sessionId || !user) return;

    clearMessages();

    async function init() {
      try {
        const s = await getSessionById(sessionId!);
        setSession(s);

        // If pipeline hasn't finished, show waiting screen and start polling
        if (!s.transcript_text_id) {
          setNotReady(true);
          setIsLoading(false);
          startPolling();
          return;
        }

        await connectClassroom(s);
      } catch {
        setFetchError(
          "Could not load this session. It may have been removed or you may not have access."
        );
      } finally {
        setIsLoading(false);
      }
    }

    function startPolling() {
      pollRef.current = setInterval(async () => {
        try {
          const s = await getSessionById(sessionId!);
          setSession(s);
          if (s.transcript_text_id) {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setNotReady(false);
            setIsLoading(true);
            await connectClassroom(s);
            setIsLoading(false);
          }
        } catch {
          // keep polling
        }
      }, 10_000);
    }

    async function connectClassroom(s: Session) {
      try {
        const history = await getChatHistory(s.id);
        for (const entry of history) {
          addMessage({
            id: crypto.randomUUID(),
            role: entry.sender,
            text: entry.message_content,
            timestamp: entry.timestamp ? new Date(entry.timestamp) : new Date(),
          });
        }
      } catch {
        toast("Could not load previous chat history.", { icon: "ℹ️", duration: 3000 });
      }

      const ws = new ChatSocket(s.id, user!.token, undefined, "classic");
      socketRef.current = ws;
      setSocket(ws);
      ws.connect();
    }

    init();

    return () => {
      socketRef.current?.disconnect();
      socketRef.current = null;
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      clearMessages();
    };
  }, [sessionId, user, clearMessages, addMessage]);

  // ── Loading ────────────────────────────────────────────
  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <svg className="animate-spin h-8 w-8 text-indigo-500" viewBox="0 0 24 24" fill="none">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
          </svg>
          <p className="text-gray-400 text-sm">Loading session…</p>
        </div>
      </div>
    );
  }

  // ── Not ready (still processing) ──────────────────────
  if (notReady) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center px-4">
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full text-center">
          <div className="w-12 h-12 rounded-2xl bg-yellow-500/10 flex items-center justify-center mx-auto mb-4">
            <svg className="w-6 h-6 text-yellow-400 animate-spin" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
            </svg>
          </div>
          <h2 className="text-white font-semibold mb-2">Session is Being Processed</h2>
          <p className="text-gray-400 text-sm mb-2">
            The AI is transcribing and indexing this lecture. This page will
            automatically update when it's ready.
          </p>
          <p className="text-gray-600 text-xs">
            Large videos can take 15–30 minutes. Checking every 10 seconds…
          </p>
        </div>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────
  if (fetchError || !session) {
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
          <h2 className="text-white font-semibold mb-2">Session Not Found</h2>
          <p className="text-gray-400 text-sm mb-6">{fetchError}</p>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600
              hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  // ── Main classroom ─────────────────────────────────────
  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden">

      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="flex items-center gap-2 flex-shrink-0">
          <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
              />
            </svg>
          </div>
          <span className="text-sm font-semibold text-white">AI Tutor</span>
        </div>

        <div className="h-4 w-px bg-gray-700 flex-shrink-0" />

        <span className="text-sm text-gray-400 truncate min-w-0">{session.title || "Session"}</span>

        {/* Panel toggle */}
        <div className="ml-auto flex-shrink-0 flex items-center gap-1 bg-gray-800 rounded-lg p-1">
          <button
            onClick={() => setRightPanel("chat")}
            className={`px-3 py-1 rounded-md text-xs font-medium transition-colors
              ${rightPanel === "chat"
                ? "bg-gray-700 text-white"
                : "text-gray-400 hover:text-gray-300"}`}
          >
            Chat
          </button>
          <button
            onClick={() => setRightPanel("quiz")}
            className={`px-3 py-1 rounded-md text-xs font-medium transition-colors
              ${rightPanel === "quiz"
                ? "bg-gray-700 text-white"
                : "text-gray-400 hover:text-gray-300"}`}
          >
            Quiz
          </button>
        </div>

        <Link
          to="/dashboard"
          className="flex-shrink-0 text-xs text-gray-500 hover:text-gray-300
            transition-colors flex items-center gap-1 ml-3"
        >
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          Dashboard
        </Link>
      </header>

      {/* Split-screen body */}
      <div className="flex flex-1 overflow-hidden flex-col md:flex-row">

        {/* Video panel — full width on mobile, 60% on md+ */}
        <div className="w-full md:w-3/5 flex-shrink-0 bg-black">
          <VideoPlayer
            videoS3Key={session.video_s3_key}
            onTimeUpdate={setVideoTimestamp}
          />
        </div>

        {/* Right panel — full width on mobile, 40% on md+ */}
        <div className="w-full md:w-2/5 flex flex-col overflow-hidden border-t md:border-t-0 md:border-l border-gray-800">
          {rightPanel === "chat" ? (
            <ChatInterface socket={socket} videoTimestamp={videoTimestamp} sessionId={session.id} />
          ) : (
            <QuizPanel sessionId={session.id} mode="classic" />
          )}
        </div>
      </div>
    </div>
  );
}
