
import toast from "react-hot-toast";
import type { SessionMode, WsIncomingMessage, WsOutgoingTextMessage } from "../types";
import { useChatStore } from "../store/chatStore";

/**
 * ChatSocket — WebSocket manager class.
 *
 * One instance is created per Classroom session and torn down
 * when the user leaves the page (React useEffect cleanup).
 *
 * Handles:
 *   - Text messages (JSON)
 *   - Voice messages (raw binary blob)
 *   - Streaming text responses → chatStore.appendToLastMessage
 *   - Base64 audio responses  → chatStore.enqueueAudio
 *   - Auto-reconnect on unexpected disconnect (up to 3 attempts)
 */

const WS_BASE_URL = import.meta.env.VITE_WS_URL ?? "ws://127.0.0.1:8000";
const MAX_RECONNECT_ATTEMPTS = 3;
const RECONNECT_DELAY_MS = 2000;

export class ChatSocket {
  private socket: WebSocket | null = null;
  private token: string;
  private wsPath: string;
  private mode?: SessionMode;
  private reconnectAttempts = 0;
  private manualClose = false; // true when WE close it — suppresses reconnect

  constructor(sessionId: string, token: string, wsPath?: string, mode?: SessionMode) {
    this.token = token;
    this.wsPath = wsPath ?? `/chat/${sessionId}`;
    this.mode = mode;
  }

  // ─────────────────────────────────────────────────────────
  // CONNECT
  // ─────────────────────────────────────────────────────────

  connect(): void { // Opens the WebSocket connection. JWT is passed as a query param.
    const params = new URLSearchParams({ token: this.token });
    if (this.mode) params.set("mode", this.mode);
    const separator = this.wsPath.includes("?") ? "&" : "?";
    const url = `${WS_BASE_URL}${this.wsPath}${separator}${params.toString()}`;

    if (location.protocol === 'https:' && !WS_BASE_URL.startsWith('wss:')) {
      console.warn('[ChatSocket] Page is HTTPS but VITE_WS_URL uses ws:// — connection will fail. Set VITE_WS_URL=wss://...');
    }

    useChatStore.getState().setConnectionStatus("connecting");

    this.socket = new WebSocket(url);
    this.socket.binaryType = "arraybuffer";

    this.socket.onopen = () => {
      if (this.reconnectAttempts > 0) {
        toast.success("Reconnected!", { id: "ws-reconnect" });
      }
      this.reconnectAttempts = 0;
      useChatStore.getState().setConnectionStatus("connected");
    };

    this.socket.onmessage = (event) => {
      this.handleMessage(event);
    };

    this.socket.onclose = () => {
      if (this.manualClose) {
        useChatStore.getState().setConnectionStatus("disconnected");
        return;
      }
      this.handleUnexpectedClose();
    };

    this.socket.onerror = () => {
      useChatStore.getState().setConnectionStatus("error");
    };
  }

  // ─────────────────────────────────────────────────────────
  // MESSAGE HANDLER
  // ─────────────────────────────────────────────────────────

  private handleMessage(event: MessageEvent): void {
    const store = useChatStore.getState();

    // Binary frame — not expected from server but guard anyway
    if (event.data instanceof ArrayBuffer) return;

    try {
      const payload: WsIncomingMessage = JSON.parse(event.data as string);

      if (payload.type === "text_done") {
        store.finalizeLastMessage();
      } else if (payload.type === "done") {
        store.markLastMessageAudioReady();
      } else if (payload.type === "audio_response") {
        if (payload.text) {
          store.appendToLastMessage(payload.text);
        }
        if (payload.audio_chunk) {
          store.appendAudioToLastMessage(payload.audio_chunk);
        }
      } else if (payload.type === "transcript") {
        store.updateLastUserMessage(payload.text);
      }
    } catch {
      if (typeof event.data === "string") {
        store.appendToLastMessage(event.data);
      }
    }
  }

  // ─────────────────────────────────────────────────────────
  // SEND TEXT
  // ─────────────────────────────────────────────────────────

  sendText(content: string, timestampSeconds?: number): void {
    if (!this.isOpen()) return;

    const message: WsOutgoingTextMessage = {
      type: "text",
      content,
      ...(timestampSeconds !== undefined && {
        timestamp_seconds: timestampSeconds,
      }),
    };

    this.socket!.send(JSON.stringify(message));
  }

  // ─────────────────────────────────────────────────────────
  // SEND AUDIO (Voice)
  // ─────────────────────────────────────────────────────────

  // Sends a raw audio Blob directly over the WebSocket. The backend expects binary audio data for voice queries.
  sendAudio(audioBlob: Blob): void {
    if (!this.isOpen()) return;
    this.socket!.send(audioBlob);
  }

  // ─────────────────────────────────────────────────────────
  // DISCONNECT
  // ─────────────────────────────────────────────────────────

  disconnect(): void {
    this.manualClose = true;
    this.socket?.close();
    this.socket = null;
  }

  // ─────────────────────────────────────────────────────────
  // AUTO-RECONNECT
  // ─────────────────────────────────────────────────────────

  private handleUnexpectedClose(): void {
    if (this.reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
      useChatStore.getState().setConnectionStatus("error");
      toast.error("Connection lost. Please refresh the page.", {
        duration: Infinity,
        id: "ws-error",
      });
      return;
    }

    useChatStore.getState().setConnectionStatus("connecting");
    this.reconnectAttempts++;
    toast("Reconnecting to AI tutor…", { id: "ws-reconnect", icon: "🔄" });

    setTimeout(() => {
      this.connect();
    }, RECONNECT_DELAY_MS);
  }

  // ─────────────────────────────────────────────────────────
  // HELPERS
  // ─────────────────────────────────────────────────────────

  isOpen(): boolean {
    return this.socket?.readyState === WebSocket.OPEN;
  }
}
