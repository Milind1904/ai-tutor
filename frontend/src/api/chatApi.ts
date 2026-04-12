import axiosClient from "./axiosClient";

export interface ChatHistoryEntry {
  sender: "user" | "ai";
  message_content: string;
  timestamp: string | null; // ISO string
}

export async function getChatHistory(sessionId: string): Promise<ChatHistoryEntry[]> {
  const { data } = await axiosClient.get<ChatHistoryEntry[]>(
    `/chat/history/${sessionId}`
  );
  return data;
}
