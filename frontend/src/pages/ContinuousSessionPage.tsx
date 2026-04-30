import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { getSessionById } from "../api/courseApi";
import AvatarPlayer from "../components/AvatarPlayer";
import QuizPanel from "../components/QuizPanel";
import type { Session } from "../types";

type Tab = "lecture" | "chat" | "quiz";

interface LectureMessage {
  index: number;
  text: string;
  audioChunk: string;
}

export default function ContinuousSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const wsRef = useRef<WebSocket | null>(null);

  const [session, setSession] = useState<Session | null>(null);
  const [tab, setTab] = useState<Tab>("lecture");
  const [lectureMessages, setLectureMessages] = useState<LectureMessage[]>([]);
  const [lectureStatus, setLectureStatus] = useState<"idle" | "streaming" | "done">("idle");
  const [lectureError, setLectureError] = useState<string | null>(null);
  const [audioQueue, setAudioQueue] = useState<string[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatMessages, setChatMessages] = useState<{ role: string; text: string }[]>([]);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const chatWsRef = useRef<WebSocket | null>(null);

  const startLecture = useCallback((s: Session) => {
    if (!user) return;
    const params = new URLSearchParams({ token: user!.token, mode: "continuous" });
    const wsBaseUrl = import.meta.env.VITE_WS_URL ?? "ws://127.0.0.1:8000";
    const wsUrl = `${wsBaseUrl}/sessions/${s.id}/lecture?${params.toString()}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    setLectureError(null);

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);

      if (msg.type === "lecture_start") {
        setLectureStatus("streaming");
      } else if (msg.type === "error") {
        setLectureStatus("done");
        setLectureError(msg.message || "Lecture failed to start.");
        toast.error(msg.message || "Lecture failed to start.");
      } else if (msg.type === "lecture_text") {
        setLectureMessages((prev) => [
          ...prev,
          { index: msg.index, text: msg.text, audioChunk: "" },
        ]);
        setTimeout(() => {
          transcriptRef.current?.scrollTo({ top: transcriptRef.current.scrollHeight, behavior: "smooth" });
        }, 50);
      } else if (msg.type === "lecture_audio") {
        if (msg.audio_chunk) {
          setAudioQueue((prev) => [...prev, msg.audio_chunk]);
          setLectureMessages((prev) =>
            prev.map((m) => (m.index === msg.index ? { ...m, audioChunk: msg.audio_chunk } : m))
          );
        }
      } else if (msg.type === "lecture_done") {
        setLectureStatus("done");
      }
    };

    ws.onerror = () => toast.error("Lecture stream error");
    ws.onclose = (event) => {
      if (event.code === 1000) return;
      const reason = event.reason || "Continuous lecture is unavailable right now.";
      setLectureError(reason);
      setLectureStatus("done");
      toast.error(reason);
    };
  }, [user]);

  useEffect(() => {
    if (!sessionId || !user) return;

    getSessionById(sessionId)
      .then((s) => {
        setSession(s);
        startLecture(s);
      })
      .catch(() => toast.error("Could not load session"));

    return () => {
      wsRef.current?.close();
      chatWsRef.current?.close();
    };
  }, [sessionId, user, startLecture]);

  function connectChatWs(s: Session): Promise<WebSocket> {
    if (chatWsRef.current?.readyState === WebSocket.OPEN) {
      return Promise.resolve(chatWsRef.current);
    }

    if (chatWsRef.current?.readyState === WebSocket.CONNECTING) {
      return new Promise((resolve, reject) => {
        const ws = chatWsRef.current!;
        const handleOpen = () => {
          ws.removeEventListener("close", handleClose);
          resolve(ws);
        };
        const handleClose = () => {
          ws.removeEventListener("open", handleOpen);
          reject(new Error("Continuous chat connection closed before it opened."));
        };
        ws.addEventListener("open", handleOpen, { once: true });
        ws.addEventListener("close", handleClose, { once: true });
      });
    }

    return new Promise((resolve, reject) => {
      const params = new URLSearchParams({ token: user!.token, mode: "continuous" });
      const wsBaseUrl = import.meta.env.VITE_WS_URL ?? "ws://127.0.0.1:8000";
      const wsUrl = `${wsBaseUrl}/chat/${s.id}?${params.toString()}`;
      const ws = new WebSocket(wsUrl);
      chatWsRef.current = ws;

      let aiText = "";
      ws.onopen = () => resolve(ws);
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        if (msg.type === "audio_response" && msg.text) {
          aiText += msg.text;
        } else if (msg.type === "done") {
          if (aiText) {
            setChatMessages((prev) => [...prev, { role: "ai", text: aiText }]);
            aiText = "";
          }
        }
      };
      ws.onerror = () => reject(new Error("Continuous chat connection failed."));
      ws.onclose = (event) => {
        if (chatWsRef.current === ws) {
          chatWsRef.current = null;
        }
        if (event.code !== 1000) {
          toast.error(event.reason || "Continuous chat disconnected.");
        }
      };
    });
  }

  async function sendChatMessage() {
    if (!chatInput.trim() || !session) return;
    const text = chatInput.trim();
    try {
      const ws = await connectChatWs(session);
      setChatInput("");
      setChatMessages((prev) => [...prev, { role: "user", text }]);
      ws.send(JSON.stringify({ type: "text", content: text }));
    } catch (error) {
      const message = error instanceof Error ? error.message : "Continuous chat is unavailable.";
      toast.error(message);
    }
  }

  if (!session) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  const tabs: Tab[] = [
    "lecture",
    ...(session.qa_enabled ? ["chat" as Tab] : []),
    ...(session.quiz_enabled ? ["quiz" as Tab] : []),
  ];

  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden text-white">
      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
            />
          </svg>
        </div>
        <span className="text-sm text-gray-400 truncate">{session.title || "Continuous Session"}</span>
        <div className="ml-auto flex items-center gap-2">
          <span className={`text-xs px-2 py-0.5 rounded-full ${
            lectureStatus === "streaming" ? "bg-green-500/20 text-green-400" :
            lectureStatus === "done" ? "bg-gray-700 text-gray-400" :
            "bg-yellow-500/20 text-yellow-400"
          }`}>
            {lectureStatus === "streaming" ? "Live" : lectureStatus === "done" ? "Ended" : "Starting…"}
          </span>
          <Link to="/dashboard" className="text-xs text-gray-500 hover:text-gray-300">Dashboard</Link>
        </div>
      </header>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden flex-col md:flex-row">
        {/* Avatar panel */}
        <div className="w-full md:w-2/5 flex-shrink-0 flex flex-col items-center justify-center gap-6 p-8 border-b md:border-b-0 md:border-r border-gray-800 bg-gray-900">
          <AvatarPlayer audioChunks={audioQueue} />
          {session.target_duration_mins && (
            <p className="text-xs text-gray-500">
              Target: ~{session.target_duration_mins} min · {lectureMessages.length} paragraphs delivered
            </p>
          )}
        </div>

        {/* Content panel */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Tabs */}
          <div className="flex-shrink-0 flex gap-1 bg-gray-900 border-b border-gray-800 px-4 pt-3 pb-0">
            {tabs.map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`px-4 py-2 text-xs font-medium rounded-t-lg capitalize transition-colors ${
                  tab === t
                    ? "bg-gray-950 text-white border border-b-0 border-gray-700"
                    : "text-gray-400 hover:text-gray-300"
                }`}
              >
                {t}
                {t === "quiz" && lectureStatus !== "done" && (
                  <span className="ml-1 text-gray-600">(after lecture)</span>
                )}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="flex-1 overflow-y-auto p-4">
            {tab === "lecture" && (
              <div ref={transcriptRef} className="space-y-4">
                {lectureError && (
                  <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
                    {lectureError}
                  </div>
                )}
                {lectureMessages.length === 0 && (
                  <p className="text-gray-500 text-sm">Lecture starting…</p>
                )}
                {lectureMessages.map((m) => (
                  <p key={m.index} className="text-gray-200 text-sm leading-relaxed">{m.text}</p>
                ))}
                {lectureStatus === "done" && (
                  <p className="text-gray-500 text-xs mt-4 italic">Lecture complete.</p>
                )}
              </div>
            )}

            {tab === "chat" && (
              <div className="flex flex-col h-full gap-3">
                <div className="flex-1 overflow-y-auto space-y-3">
                  {chatMessages.map((m, i) => (
                    <div key={i} className={`text-sm p-3 rounded-lg max-w-xs ${
                      m.role === "user"
                        ? "bg-indigo-600 ml-auto text-white"
                        : "bg-gray-800 text-gray-200"
                    }`}>
                      {m.text}
                    </div>
                  ))}
                </div>
                <div className="flex gap-2 flex-shrink-0">
                  <input
                    className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-indigo-500"
                    placeholder="Ask a question…"
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
                  />
                  <button
                    onClick={sendChatMessage}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 rounded-lg text-sm text-white"
                  >
                    Send
                  </button>
                </div>
              </div>
            )}

            {tab === "quiz" && (
              lectureStatus === "done" ? (
                <QuizPanel sessionId={session.id} mode="continuous" />
              ) : (
                <p className="text-gray-500 text-sm">Quiz unlocks after the lecture ends.</p>
              )
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
