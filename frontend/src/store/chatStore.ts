import { create } from "zustand";
import type { ChatMessage, WsConnectionStatus } from "../types";

interface ChatState {
  messages: ChatMessage[];
  addMessage: (message: ChatMessage) => void;
  appendToLastMessage: (chunk: string) => void;
  appendAudioToLastMessage: (chunk: string) => void;
  markLastMessageAudioReady: () => void;
  finalizeLastMessage: () => void;
  clearMessages: () => void;
  updateLastUserMessage: (text: string) => void;

  connectionStatus: WsConnectionStatus;
  setConnectionStatus: (status: WsConnectionStatus) => void;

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

  appendAudioToLastMessage: (chunk) =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === "ai") {
        messages[messages.length - 1] = {
          ...last,
          audioChunks: [...(last.audioChunks ?? []), chunk],
        };
      }
      return { messages };
    }),

  markLastMessageAudioReady: () =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === "ai") {
        messages[messages.length - 1] = { ...last, audioReady: true };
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

  updateLastUserMessage: (text) =>
    set((state) => {
      const messages = [...state.messages];
      for (let i = messages.length - 1; i >= 0; i--) {
        if (messages[i].role === "user") {
          messages[i] = { ...messages[i], text };
          break;
        }
      }
      return { messages };
    }),

  connectionStatus: "idle",
  setConnectionStatus: (status) => set({ connectionStatus: status }),

  isRecording: false,
  setIsRecording: (recording) => set({ isRecording: recording }),
}));
