import axiosClient from "./axiosClient";
import type {
  QuizQuestion,
  QuizRegenerateRequest,
  QuizSubmitResponse,
  QuizSubmitRequest,
  SessionMode,
} from "../types";

export async function generateQuiz(
  sessionId: string,
  numQuestions?: number,
  mode?: SessionMode
): Promise<QuizQuestion[]> {
  const params = {
    ...(numQuestions ? { num_questions: numQuestions } : {}),
    ...(mode ? { mode } : {}),
  };
  const { data } = await axiosClient.get<{ questions: QuizQuestion[] }>(
    `/quiz/generate/${sessionId}`,
    { params }
  );
  return data.questions ?? [];
}

export async function submitQuiz(payload: QuizSubmitRequest): Promise<QuizSubmitResponse> {
  const { data } = await axiosClient.post<QuizSubmitResponse>("/quiz/submit", payload);
  return data;
}

export async function regenerateQuiz(
  sessionId: string,
  payload: QuizRegenerateRequest,
  numQuestions?: number
): Promise<QuizQuestion[]> {
  const params = numQuestions ? { num_questions: numQuestions } : {};
  const { data } = await axiosClient.post<{ questions: QuizQuestion[] }>(
    `/quiz/${sessionId}/regenerate`,
    payload,
    { params }
  );
  return data.questions ?? [];
}

export async function generateYouTubeQuiz(sessionId: string, numQuestions?: number): Promise<QuizQuestion[]> {
  const params = numQuestions ? { num_questions: numQuestions } : {};
  const { data } = await axiosClient.get<{ questions: QuizQuestion[] }>(
    `/youtube/quiz/${sessionId}`,
    { params }
  );
  return data.questions ?? [];
}

export async function submitYouTubeQuiz(payload: QuizSubmitRequest): Promise<QuizSubmitResponse> {
  const { data } = await axiosClient.post<QuizSubmitResponse>("/youtube/quiz/submit", payload);
  return data;
}
