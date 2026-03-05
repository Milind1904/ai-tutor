// ─────────────────────────────────────────────────────────────
// AUTH
// ─────────────────────────────────────────────────────────────

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
}

export interface AuthMeResponse {
  id: string;
  email: string;
  role: "admin" | "trainee";
}

export interface AuthUser {
  id: string;
  email: string;
  role: "admin" | "trainee";
  token: string;
}

// NOTE: The UI label is "Email" but the form field key sent to the
// backend MUST be "username" — this is a FastAPI OAuth2 convention.
export interface LoginCredentials {
  username: string;
  password: string;
}

// ─────────────────────────────────────────────────────────────
// COURSES & SESSIONS
// ─────────────────────────────────────────────────────────────

export interface Course {
  id: string;
  title: string;
  description: string;
}

export interface CreateCoursePayload {
  title: string;
  description: string;
}

// PUT /courses/{id} uses the same shape
export type UpdateCoursePayload = CreateCoursePayload;

/**
 * IMPORTANT — Two separate identifiers:
 *   session.id          → WebSocket URL + quiz endpoints
 *   session.video_s3_key → GET /admin/stream/{video_s3_key} only
 * Never swap these. The backend will silently fail or 404.
 */
export interface Session {
  id: string;
  course_id: string;
  video_s3_key: string;
}

// ─────────────────────────────────────────────────────────────
// UPLOAD
// ─────────────────────────────────────────────────────────────

export interface UploadResponse {
  message: string;
  video_s3_key: string;
}

// ─────────────────────────────────────────────────────────────
// WEBSOCKET & CHAT
// ─────────────────────────────────────────────────────────────

export type MessageRole = "user" | "ai";

export interface ChatMessage {
  id: string;            // Client-generated UUID for React key prop
  role: MessageRole;
  text: string;
  timestamp: Date;
  isStreaming?: boolean; // true while AI is still appending chunks
}

// Sent TO the server (text mode)
export interface WsOutgoingTextMessage {
  type: "text";
  content: string;
  timestamp_seconds?: number; // Current video position for AI context
}

// Received FROM the server
export interface WsIncomingMessage {
  type: "audio_response";
  text: string;
  audio_chunk: string; // Base64-encoded MP3/WAV
}

export type WsConnectionStatus =
  | "idle"
  | "connecting"
  | "connected"
  | "disconnected"
  | "error";

// ─────────────────────────────────────────────────────────────
// QUIZ
// ─────────────────────────────────────────────────────────────

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_answer: number; // Zero-based index
  explanation: string;
}

export interface QuizPayload {
  session_id: string;
  questions: QuizQuestion[];
}

/**
 * One answer entry in the submit payload.
 * Both user_answer and correct_answer are zero-based integer indices.
 */
export interface QuizAnswerItem {
  question: string;
  user_answer: number;
  correct_answer: number;
}

export interface QuizSubmitRequest {
  session_id: string;
  // user_id is intentionally omitted — backend extracts it from the JWT
  answers: QuizAnswerItem[];
}

export interface QuizSubmitResponse {
  message: string;
  score: number;
  total: number;
  percentage: number;
}

// ─────────────────────────────────────────────────────────────
// ANALYTICS
// ─────────────────────────────────────────────────────────────

export interface UserAnalyticsHistory {
  session_id: string;
  score: number;
  total: number;
  percentage: number;
}

export interface UserAnalyticsResponse {
  user_id: string;
  total_quizzes_taken: number;
  overall_average_percentage: number;
  history: UserAnalyticsHistory[];
}

/**
 * GET /analytics/admin/
 * Admin-only. JWT must have role: "admin" or backend returns 403.
 */
export interface AdminAnalyticsResponse {
  total_registered_trainees: number;
  active_sessions: number;
  total_quizzes_taken: number;
  global_average_score: number;
}