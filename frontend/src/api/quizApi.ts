import axiosClient from "./axiosClient";
import type { QuizQuestion, QuizSubmitResponse } from "../types";

export interface QuizSubmitPayload {
  session_id: string;
  answers: { question: string; user_answer: number; correct_answer: number }[];
}

export async function generateQuiz(sessionId: string, numQuestions?: number): Promise<QuizQuestion[]> {
  const params = numQuestions ? { num_questions: numQuestions } : {};
  const { data } = await axiosClient.get<{ questions: QuizQuestion[] }>(
    `/quiz/generate/${sessionId}`,
    { params }
  );
  return data.questions ?? [];
}

export async function submitQuiz(payload: QuizSubmitPayload): Promise<QuizSubmitResponse> {
  const { data } = await axiosClient.post<QuizSubmitResponse>("/quiz/submit", payload);
  return data;
}
