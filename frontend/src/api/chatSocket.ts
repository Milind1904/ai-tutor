
import type { WsIncomingMessage, WsOutgoingTextMessage } from "../types";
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
  private sessionId: string;
  private token: string;
  private reconnectAttempts = 0;
  private manualClose = false; // true when WE close it — suppresses reconnect

  constructor(sessionId: string, token: string) {
    this.sessionId = sessionId;
    this.token = token;
  }

  // ─────────────────────────────────────────────────────────
  // CONNECT
  // ─────────────────────────────────────────────────────────

  connect(): void { // Opens the WebSocket connection. JWT is passed as a query param.
    const url = `${WS_BASE_URL}/chat/${this.sessionId}?token=${this.token}`; 

    useChatStore.getState().setConnectionStatus("connecting");

    this.socket = new WebSocket(url);
    this.socket.binaryType = "arraybuffer";

    this.socket.onopen = () => {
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
    if (event.data instanceof ArrayBuffer) {
      return;
    }

    try {
      const payload: WsIncomingMessage = JSON.parse(event.data as string);

      if (payload.type === "audio_response") {
        // Append text chunk to the streaming AI message
        if (payload.text) {
          store.appendToLastMessage(payload.text);
        }

        // Push Base64 audio chunk to the queue for AudioPlayer to consume
        if (payload.audio_chunk) {
          store.enqueueAudio(payload.audio_chunk);
        }
      }
    } catch {
      if (typeof event.data === "string") { // If the message is a Non-JSON string.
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
      return;
    }

    useChatStore.getState().setConnectionStatus("connecting");
    this.reconnectAttempts++;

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