import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import type { ChatSocket } from "../api/chatSocket";
import { useChatStore } from "../store/chatStore";
import type { ChatMessage } from "../types";
import VoiceRecorder from "./VoiceRecorder";
import { deleteChatHistory } from "../api/chatApi";

interface ChatInterfaceProps {
  socket: ChatSocket | null;
  videoTimestamp: number;
  sessionId: string;
}

type BannerConfig = { show: boolean; colorClass: string; text: string };

function getBannerConfig(
  status: ReturnType<typeof useChatStore.getState>["connectionStatus"]
): BannerConfig {
  switch (status) {
    case "idle":
    case "connecting":
      return { show: true, colorClass: "bg-yellow-500/10 border-yellow-500/20 text-yellow-400", text: "Connecting to AI tutor…" };
    case "connected":
      return { show: false, colorClass: "", text: "" };
    case "disconnected":
      return { show: true, colorClass: "bg-orange-500/10 border-orange-500/20 text-orange-400", text: "Connection lost. Reconnecting…" };
    case "error":
      return { show: true, colorClass: "bg-red-500/10 border-red-500/20 text-red-400", text: "Connection failed. Please refresh to retry." };
  }
}

// ── Per-instance audio controller (useRef) ──────────────────────
// Stored in a ref so it never causes re-renders.
// gen (generation counter) invalidates any in-flight playback chain
// the moment stopAudio() is called — preventing double-play.

interface AudioController {
  gen: number;
  audio: HTMLAudioElement | null;
  url: string | null;
}

// ── Audio button for a single AI message ───────────────────────

function AudioButton({ msg, playingId, onPlay, onStop }: {
  msg: ChatMessage;
  playingId: string | null;
  onPlay: (msg: ChatMessage) => void;
  onStop: () => void;
}) {
  const hasAudio = (msg.audioChunks?.length ?? 0) > 0;
  if (!hasAudio) return null;

  const isPlaying = playingId === msg.id;

  return (
    <button
      onClick={() => isPlaying ? onStop() : onPlay(msg)}
      title={isPlaying ? "Stop audio" : "Play audio"}
      className="inline-flex items-center ml-1.5 text-gray-500 hover:text-indigo-400 transition-colors"
    >
      {isPlaying ? (
        <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24">
          <rect x="6" y="6" width="12" height="12" rx="1" />
        </svg>
      ) : (
        <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24">
          <path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/>
        </svg>
      )}
    </button>
  );
}

// ── Main component ──────────────────────────────────────────────

export default function ChatInterface({ socket, videoTimestamp, sessionId }: ChatInterfaceProps) {
  const { messages, connectionStatus, addMessage, clearMessages } = useChatStore();
  const [input, setInput] = useState("");
  const [playingId, setPlayingId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  // Per-instance audio controller — useRef prevents shared state across
  // multiple mounted ChatInterface instances and avoids re-render overhead.
  const audioRef = useRef<AudioController>({ gen: 0, audio: null, url: null });

  const msgCountRef = useRef(messages.length);
  useEffect(() => {
    const newCount = messages.length;
    if (newCount !== msgCountRef.current) {
      msgCountRef.current = newCount;
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    // Streaming updates (same message growing): CSS overflow-anchor keeps bottom in view
  }, [messages]);

  function stopAudio() {
    audioRef.current.gen++;
    if (audioRef.current.audio) {
      audioRef.current.audio.onended = null;
      audioRef.current.audio.onerror = null;
      audioRef.current.audio.pause();
      audioRef.current.audio = null;
    }
    if (audioRef.current.url) {
      URL.revokeObjectURL(audioRef.current.url);
      audioRef.current.url = null;
    }
    setPlayingId(null);
  }

  async function playChunks(msg: ChatMessage) {
    stopAudio();
    const myGen = audioRef.current.gen;
    setPlayingId(msg.id);

    for (const b64 of (msg.audioChunks ?? [])) {
      if (audioRef.current.gen !== myGen) return;
      if (!b64) continue;

      const binary = atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      const blob = new Blob([bytes], { type: "audio/mpeg" });
      const url = URL.createObjectURL(blob);
      audioRef.current.url = url;

      const audio = new Audio(url);
      audioRef.current.audio = audio;

      await new Promise<void>((resolve) => {
        audio.onended = () => resolve();
        audio.onerror = () => resolve();
        audio.play().catch(() => resolve());
      });

      if (audioRef.current.url === url) {
        URL.revokeObjectURL(url);
        audioRef.current.url = null;
      }
      audioRef.current.audio = null;
    }

    if (audioRef.current.gen === myGen) setPlayingId(null);
  }

  // Stop audio on unmount — placed after stopAudio declaration to satisfy lint hoisting rule
  useEffect(() => () => { stopAudio(); }, []);

  function handlePlay(msg: ChatMessage) {
    if (!msg.audioChunks?.length) return;
    playChunks(msg);
  }

  function handleStop() {
    stopAudio();
  }

  function handleSend() {
    const content = input.trim();
    if (!content || !socket?.isOpen()) return;
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";

    addMessage({ id: crypto.randomUUID(), role: "user", text: content, timestamp: new Date() });
    addMessage({ id: crypto.randomUUID(), role: "ai", text: "", timestamp: new Date(), isStreaming: true });
    socket.sendText(content, videoTimestamp);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  }

  function handleInput(e: React.ChangeEvent<HTMLTextAreaElement>) {
    setInput(e.target.value);
    const el = e.target;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 120)}px`;
  }

  const banner = getBannerConfig(connectionStatus);
  const canSend = !!input.trim() && socket?.isOpen();

  return (
    <div className="flex flex-col h-full bg-gray-900">

      {banner.show && (
        <div className={`flex-shrink-0 px-4 py-2 border-b text-xs font-medium ${banner.colorClass}`}>
          <span className="flex items-center gap-1.5">
            <span className="inline-block w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
            {banner.text}
          </span>
        </div>
      )}

      <div className="flex-shrink-0 px-4 py-3 border-b border-gray-800 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-white">AI Tutor</h2>
          <p className="text-xs text-gray-500 mt-0.5">Ask anything about the lecture</p>
        </div>
        {messages.length > 0 && (
          <button
            onClick={async () => {
              stopAudio();
              try {
                await deleteChatHistory(sessionId);
              } catch {
                // Non-critical — clear locally even if delete fails
              }
              clearMessages();
            }}
            title="Start a new chat"
            className="text-xs text-gray-500 hover:text-gray-300 transition-colors px-2 py-1
              rounded-lg hover:bg-gray-800"
          >
            New chat
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-indigo-600/20 flex items-center justify-center">
              <svg className="w-6 h-6 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                  d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"
                />
              </svg>
            </div>
            <div>
              <p className="text-sm text-gray-400 font-medium">Start a conversation</p>
              <p className="text-xs text-gray-600 mt-1">Type a question or hold the mic to speak</p>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[82%] px-3.5 py-2.5 rounded-2xl text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-indigo-600 text-white rounded-tr-sm"
                    : "bg-gray-800 text-gray-100 rounded-tl-sm"
                }`}
              >
                {msg.role === "user" ? (
                  <p className="whitespace-pre-wrap break-words">{msg.text}</p>
                ) : (
                  <div className="prose-chat break-words">
                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={{
                        p: ({ children }) => <p className="mb-1.5 last:mb-0">{children}</p>,
                        strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
                        em: ({ children }) => <em className="italic text-gray-300">{children}</em>,
                        ul: ({ children }) => <ul className="list-disc list-outside space-y-0.5 my-1.5 pl-4">{children}</ul>,
                        ol: ({ children }) => <ol className="list-decimal list-outside space-y-0.5 my-1.5 pl-4">{children}</ol>,
                        li: ({ children }) => <li className="text-gray-200 pl-0.5">{children}</li>,
                        h2: ({ children }) => <h2 className="font-semibold text-white text-sm mt-2 mb-1">{children}</h2>,
                        h3: ({ children }) => <h3 className="font-semibold text-gray-200 text-sm mt-1.5 mb-0.5">{children}</h3>,
                        // pre is rendered by the code component — pass through transparently
                        pre: ({ children }) => <>{children}</>,
                        code: ({ className, children }) => {
                          const match = /language-(\w+)/.exec(className || "");
                          const content = String(children);
                          // Block code: has language tag OR multi-line (fenced without lang)
                          if (match) {
                            return (
                              <div className="my-2.5 rounded-lg overflow-hidden border border-gray-700 text-left">
                                <div className="flex items-center gap-2 px-4 py-2 bg-gray-900 border-b border-gray-700">
                                  <div className="flex gap-1.5">
                                    <div className="w-2 h-2 rounded-full bg-red-500/60" />
                                    <div className="w-2 h-2 rounded-full bg-yellow-500/60" />
                                    <div className="w-2 h-2 rounded-full bg-green-500/60" />
                                  </div>
                                  <span className="text-xs text-gray-500 font-mono">{match[1]}</span>
                                </div>
                                <SyntaxHighlighter
                                  language={match[1]}
                                  style={vscDarkPlus}
                                  customStyle={{ margin: 0, borderRadius: 0, padding: "1rem", fontSize: "0.72rem", lineHeight: "1.6", background: "#0d1117" }}
                                  PreTag="div"
                                >
                                  {content.replace(/\n$/, "")}
                                </SyntaxHighlighter>
                              </div>
                            );
                          }
                          if (content.includes("\n")) {
                            return (
                              <div className="my-2.5 rounded-lg overflow-hidden border border-gray-700">
                                <pre className="bg-[#0d1117] p-4 overflow-x-auto text-xs font-mono text-gray-300 leading-relaxed">
                                  {children}
                                </pre>
                              </div>
                            );
                          }
                          // Inline code
                          return <code className="bg-gray-700 text-indigo-300 px-1 py-0.5 rounded text-xs font-mono">{children}</code>;
                        },
                        blockquote: ({ children }) => <blockquote className="border-l-2 border-indigo-500 pl-2 text-gray-400 my-1">{children}</blockquote>,
                        table: ({ children }) => (
                          <div className="overflow-x-auto my-2">
                            <table className="w-full text-xs border-collapse">{children}</table>
                          </div>
                        ),
                        thead: ({ children }) => <thead>{children}</thead>,
                        tbody: ({ children }) => <tbody>{children}</tbody>,
                        tr: ({ children }) => <tr className="border-b border-gray-700">{children}</tr>,
                        th: ({ children }) => <th className="text-left font-semibold text-white py-1.5 pr-3 whitespace-nowrap">{children}</th>,
                        td: ({ children }) => <td className="text-gray-300 py-1.5 pr-3 align-top">{children}</td>,
                      }}
                    >
                      {msg.text}
                    </ReactMarkdown>
                    {msg.isStreaming && (
                      <span className="inline-block w-0.5 h-3.5 bg-current ml-0.5 align-middle animate-pulse" />
                    )}
                    <AudioButton
                      msg={msg}
                      playingId={playingId}
                      onPlay={handlePlay}
                      onStop={handleStop}
                    />
                  </div>
                )}
                <p className={`text-xs mt-1 ${msg.role === "user" ? "text-indigo-300" : "text-gray-500"}`}>
                  {msg.timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                </p>
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} style={{ overflowAnchor: "auto" }} />
      </div>

      <div className="flex-shrink-0 px-4 py-3 border-t border-gray-800">
        <div className="flex items-end gap-2">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder="Ask about the lecture…"
            className="flex-1 px-3 py-2 bg-gray-800 border border-gray-700 rounded-xl text-sm
              text-white placeholder-gray-500 focus:outline-none focus:ring-2
              focus:ring-indigo-500 focus:border-transparent resize-none transition-colors
              overflow-y-auto"
            style={{ minHeight: "40px", maxHeight: "120px" }}
          />
          <button
            onClick={handleSend}
            disabled={!canSend}
            title="Send message"
            className="flex-shrink-0 w-10 h-10 rounded-xl bg-indigo-600 hover:bg-indigo-500
              disabled:opacity-40 disabled:cursor-not-allowed text-white flex items-center
              justify-center transition-colors focus:outline-none focus:ring-2
              focus:ring-indigo-500 focus:ring-offset-2 focus:ring-offset-gray-900"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
            </svg>
          </button>
          <VoiceRecorder socket={socket} />
        </div>
        <p className="text-xs text-gray-600 mt-1.5 select-none">
          Enter to send · Shift+Enter for new line · Hold mic to speak
        </p>
      </div>
    </div>
  );
}
