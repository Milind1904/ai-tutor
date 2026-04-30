// ─────────────────────────────────────────────────────────────
// AUTH
// ─────────────────────────────────────────────────────────────

/**
 * POST /auth/login response.
 * Request MUST be sent as application/x-www-form-urlencoded.
 * axiosClient handles the encoding automatically.
 */
export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
}

/**
 * GET /auth/me response.
*/
export interface AuthMeResponse {
  id: string;       // UUIDv4
  email: string;
  role: "admin" | "trainee";
}


export interface AuthUser {
  id: string;       // UUIDv4
  email: string;
  role: "admin" | "trainee";
  token: string;    // Raw JWT — never log this, never expose in URLs
}


export interface LoginCredentials {
  username: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
}

export interface RegisterResponse {
  message: string;
  user_id: string;  // UUIDv4
  email: string;
  role: "trainee";  // Always trainee — enforced by backend
}

// ─────────────────────────────────────────────────────────────
// COURSES & SESSIONS
// ─────────────────────────────────────────────────────────────

export type SessionMode = "classic" | "continuous" | "interactive";

export interface Course {
  id: string;
  title: string;
  description?: string;
  enabled_modes?: SessionMode[];
  target_duration_mins?: number;
  qa_enabled?: boolean;
  quiz_enabled?: boolean;
  admin_instructions?: string;
}

export interface CreateCoursePayload {
  title: string;
  description: string;
  enabled_modes?: SessionMode[];
  target_duration_mins?: number;
  qa_enabled?: boolean;
  quiz_enabled?: boolean;
  admin_instructions?: string;
}

export type UpdateCoursePayload = Partial<CreateCoursePayload>;

export interface Document {
  id: string;
  title: string;
  file_type: string;  // 'pdf' | 'ppt' | 'pptx'
  course_id?: string;
  chroma_key: string;
  status: 'processing' | 'ready' | 'error';
}

export interface QuizAttempt {
  id: string;
  session_id: string;
  score: number;
  wrong_topics: string[];
  created_at: string;
}

export interface QuizRegenerateRequest {
  mode: 'fresh' | 'adaptive';
  session_mode?: SessionMode;
  attempt_id?: string;
}


export interface Session {
  id: string;
  course_id: string;
  video_s3_key: string;
  transcript_text_id?: string;
  title?: string;
  session_type?: SessionMode;
  target_duration_mins?: number;
  qa_enabled?: boolean;
  quiz_enabled?: boolean;
  admin_instructions?: string;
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
  id: string;              // Client-generated UUID — only used as React key
  role: MessageRole;
  text: string;
  timestamp: Date;
  isStreaming?: boolean;   // true while AI is still appending text chunks
  audioChunks?: string[];  // Base64 audio chunks accumulated per-message
  audioReady?: boolean;    // true once all TTS for this message has arrived
}

export interface WsOutgoingTextMessage {
  type: "text";
  content: string;
  timestamp_seconds?: number; // Current video position — gives AI context
}

export type WsIncomingMessage =
  | { type: "audio_response"; text: string; audio_chunk: string }
  | { type: "text_done" }
  | { type: "done" }
  | { type: "transcript"; text: string };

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
  correct_answer: number; 
  explanation: string;
}

export interface QuizPayload {
  session_id: string;
  questions: QuizQuestion[];
}


export interface QuizAnswerItem {
  question: string;
  user_answer: number;    
  correct_answer: number; 
}

export interface QuizSubmitRequest {
  session_id: string;
  mode?: SessionMode;
  answers: QuizAnswerItem[];
  questions?: QuizQuestion[];
}

export interface QuizSubmitResponse {
  message: string;
  user_id?: string;
  score: number;
  total: number;
  percentage: number;
  attempt_id?: string | null;
}

// ─────────────────────────────────────────────────────────────
// YOUTUBE
// ─────────────────────────────────────────────────────────────

export interface YouTubeSession {
  id: string;
  youtube_url: string;
  video_id: string;
  title?: string;
  status: "processing" | "ready" | "failed";
  transcript_text_id?: string;
  created_at?: string;
}

export interface YouTubeCreateRequest {
  url: string;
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

/**
 * GET /analytics/user/
 * Trainee only. user_id extracted from JWT server-side.
 */
export interface UserAnalyticsResponse {
  user_id: string;
  total_quizzes_taken: number;
  overall_average_percentage: number;
  history: UserAnalyticsHistory[];
}

/**
 * GET /analytics/admin/
 * Admin only. Returns 403 if called with a trainee JWT.
 */
export interface AdminAnalyticsResponse {
  total_registered_trainees: number;
  active_sessions: number;
  total_quizzes_taken: number;
  global_average_score: number;
}
