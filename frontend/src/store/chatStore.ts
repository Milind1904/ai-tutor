
import { create } from "zustand";
import type { ChatMessage, WsConnectionStatus } from "../types";

interface ChatState {
  // Messages
  messages: ChatMessage[];
  addMessage: (message: ChatMessage) => void;

  appendToLastMessage: (chunk: string) => void; // Appends a text chunk to the last AI message in the array. Creates the "typing" streaming effect.

  finalizeLastMessage: () => void; // Marks the last AI message as no longer streaming.

  clearMessages: () => void;

  // WebSocket connection status
  connectionStatus: WsConnectionStatus;
  setConnectionStatus: (status: WsConnectionStatus) => void;

  // Audio queue for TTS
  audioQueue: string[];
  enqueueAudio: (base64Chunk: string) => void; // Each incoming audio_chunk (Base64 string) is pushed here. Plays chunks sequentially so audio never overlaps.
  dequeueAudio: () => void;

  // Voice recording for STT
  isRecording: boolean;
  setIsRecording: (recording: boolean) => void;
}

export const useChatStore = create<ChatState>((set) => ({

  messages: [],

  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),

  appendToLastMessage: (chunk) =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === "ai") {
        messages[messages.length - 1] = {
          ...last,
          text: last.text + chunk,
          isStreaming: true,
        };
      }
      return { messages };
    }),

  finalizeLastMessage: () =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === "ai") {
        messages[messages.length - 1] = { ...last, isStreaming: false };
      }
      return { messages };
    }),

  clearMessages: () => set({ messages: [] }),

  
  connectionStatus: "idle",
  setConnectionStatus: (status) => set({ connectionStatus: status }),

  
  audioQueue: [],

  enqueueAudio: (base64Chunk) =>
    set((state) => ({ audioQueue: [...state.audioQueue, base64Chunk] })),

  dequeueAudio: () =>
    set((state) => ({ audioQueue: state.audioQueue.slice(1) })),

  
  isRecording: false,
  setIsRecording: (recording) => set({ isRecording: recording }),
}));