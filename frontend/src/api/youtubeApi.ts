import axiosClient from "./axiosClient";
import type { YouTubeSession, YouTubeCreateRequest } from "../types";

export async function createYouTubeSession(payload: YouTubeCreateRequest): Promise<YouTubeSession> {
  const { data } = await axiosClient.post<YouTubeSession>("/youtube/sessions", payload);
  return data;
}

export async function getYouTubeSessions(): Promise<YouTubeSession[]> {
  const { data } = await axiosClient.get<YouTubeSession[]>("/youtube/sessions");
  return data;
}

export async function getYouTubeSessionById(id: string): Promise<YouTubeSession> {
  const { data } = await axiosClient.get<YouTubeSession>(`/youtube/sessions/${id}`);
  return data;
}

export async function deleteYouTubeSession(id: string): Promise<void> {
  await axiosClient.delete(`/youtube/sessions/${id}`);
}
