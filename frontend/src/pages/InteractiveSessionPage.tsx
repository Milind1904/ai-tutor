import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { getSessionById } from "../api/courseApi";
import AvatarPlayer from "../components/AvatarPlayer";
import type { Session } from "../types";

interface Message {
  id: string;
  role: "user" | "ai";
  text: string;
  audioChunks: string[];
}

export default function InteractiveSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const wsRef = useRef<WebSocket | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);

  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [textInput, setTextInput] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [allAudioChunks, setAllAudioChunks] = useState<string[]>([]);
  const [connectionError, setConnectionError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const connectWs = useCallback((s: Session) => {
    if (!user) return;
    const params = new URLSearchParams({ token: user!.token, mode: "interactive" });
    const wsBaseUrl = import.meta.env.VITE_WS_URL ?? "ws://127.0.0.1:8000";
    const wsUrl = `${wsBaseUrl}/chat/${s.id}?${params.toString()}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    setConnectionError(null);

    let currentAiId = "";
    let currentText = "";

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);

      if (msg.type === "transcript") {
        setMessages((prev) => [...prev, {
          id: crypto.randomUUID(),
          role: "user",
          text: msg.text,
          audioChunks: [],
        }]);
      } else if (msg.type === "audio_response") {
        if (!currentAiId) {
          currentAiId = crypto.randomUUID();
          setMessages((prev) => [...prev, { id: currentAiId, role: "ai", text: "", audioChunks: [] }]);
        }
        if (msg.text) {
          currentText += msg.text;
          setMessages((prev) =>
            prev.map((m) => (m.id === currentAiId ? { ...m, text: currentText } : m))
          );
        }
        if (msg.audio_chunk) {
          setAllAudioChunks((prev) => [...prev, msg.audio_chunk]);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === currentAiId
                ? { ...m, audioChunks: [...m.audioChunks, msg.audio_chunk] }
                : m
            )
          );
        }
      } else if (msg.type === "done") {
        currentAiId = "";
        currentText = "";
      }
    };

    ws.onerror = () => toast.error("Connection error");
    ws.onclose = (event) => {
      if (event.code === 1000) return;
      const reason = event.reason || "Interactive session is unavailable right now.";
      setConnectionError(reason);
      toast.error(reason);
    };
  }, [user]);

  useEffect(() => {
    if (!sessionId || !user) return;

    getSessionById(sessionId)
      .then((s) => {
        setSession(s);
        connectWs(s);
      })
      .catch(() => toast.error("Could not load session"));

    return () => {
      wsRef.current?.close();
      recorderRef.current?.stop();
    };
  }, [sessionId, user, connectWs]);

  function sendText() {
    if (!textInput.trim() || !wsRef.current) return;
    if (wsRef.current.readyState !== WebSocket.OPEN) {
      toast.error("Interactive session is still connecting.");
      return;
    }
    const text = textInput.trim();
    setTextInput("");
    setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", text, audioChunks: [] }]);
    wsRef.current.send(JSON.stringify({ type: "text", content: text }));
  }

  async function toggleRecording() {
    if (isRecording) {
      recorderRef.current?.stop();
      setIsRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(e.data);
        }
      };

      recorder.onstop = () => stream.getTracks().forEach((t) => t.stop());
      recorder.start(250);
      setIsRecording(true);
    } catch {
      toast.error("Microphone access denied");
    }
  }

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  if (!session) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden text-white">
      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
            />
          </svg>
        </div>
        <span className="text-sm text-gray-400 truncate">{session.title || "Interactive Session"}</span>
        <Link to="/dashboard" className="ml-auto text-xs text-gray-500 hover:text-gray-300">Dashboard</Link>
      </header>

      {/* Body */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Avatar */}
        <div className="flex-shrink-0 flex justify-center py-6 bg-gray-900 border-b border-gray-800">
          <AvatarPlayer
            audioChunks={allAudioChunks}
          />
        </div>

        {/* Conversation */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {connectionError && (
            <div className="mx-auto max-w-xl rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
              {connectionError}
            </div>
          )}
          {messages.length === 0 && (
            <p className="text-center text-gray-500 text-sm mt-8">
              Ask a question to start the session.
            </p>
          )}
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div className={`max-w-xs md:max-w-md px-4 py-2 rounded-2xl text-sm leading-relaxed ${
                m.role === "user"
                  ? "bg-indigo-600 text-white rounded-br-sm"
                  : "bg-gray-800 text-gray-200 rounded-bl-sm"
              }`}>
                {m.text}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Input bar */}
        <div className="flex-shrink-0 p-4 bg-gray-900 border-t border-gray-800 flex gap-2">
          <button
            onClick={toggleRecording}
            className={`flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center transition-colors ${
              isRecording
                ? "bg-red-600 hover:bg-red-500 animate-pulse"
                : "bg-gray-700 hover:bg-gray-600"
            }`}
            title={isRecording ? "Stop recording" : "Start voice input"}
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"
              />
            </svg>
          </button>

          <input
            className="flex-1 bg-gray-800 border border-gray-700 rounded-xl px-4 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-indigo-500"
            placeholder="Or type your question…"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendText()}
          />

          <button
            onClick={sendText}
            disabled={!textInput.trim()}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-xl text-sm text-white"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
