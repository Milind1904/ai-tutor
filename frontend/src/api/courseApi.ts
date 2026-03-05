
import axiosClient from "./axiosClient";
import type {
  Course,
  CreateCoursePayload,
  UpdateCoursePayload,
  Session,
  UploadResponse,
} from "../types";

// ─────────────────────────────────────────────────────────────
// COURSES
// ─────────────────────────────────────────────────────────────

// Available to both Admin and Trainee
export async function getCourses(): Promise<Course[]> {
  const { data } = await axiosClient.get<Course[]>("/courses/");
  return data;
}

// Admin only
export async function createCourse(
  payload: CreateCoursePayload
): Promise<Course> {
  const { data } = await axiosClient.post<Course>("/courses/", payload);
  return data;
}

// Admin only
export async function updateCourse(
  id: string,
  payload: UpdateCoursePayload
): Promise<Course> {
  const { data } = await axiosClient.put<Course>(`/courses/${id}`, payload);
  return data;
}

// Admin only
export async function deleteCourse(id: string): Promise<void> {
  await axiosClient.delete(`/courses/${id}`);
}

// ─────────────────────────────────────────────────────────────
// SESSIONS
// ─────────────────────────────────────────────────────────────

// Available to both Admin and Trainee
export async function getSessionsByCourse(
  courseId: string
): Promise<Session[]> {
  const { data } = await axiosClient.get<Session[]>(
    `/sessions/course/${courseId}`
  );
  return data;
}

// ─────────────────────────────────────────────────────────────
// VIDEO UPLOAD
// Admin only
// ─────────────────────────────────────────────────────────────

/**
 * POST /admin/upload
 *
 * Takes a File object from an <input type="file"> element.
 * onProgress callback receives 0–100 so the UI can drive a progress bar.
 *
 * WHY onUploadProgress?
 * Video files are large. Without a progress callback, the user sees nothing
 * for 30–60 seconds and assumes the upload broke. This is called in the
 * Axios config and fires as the browser streams bytes to the server.
 */

export async function uploadVideo(
  file: File,
  onProgress?: (percentage: number) => void
): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const { data } = await axiosClient.post<UploadResponse>(
    "/admin/upload",
    formData,
    {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (event) => {
        if (onProgress && event.total) {
          const percentage = Math.round((event.loaded * 100) / event.total);
          onProgress(percentage);
        }
      },
    }
  );

  return data;
}

// ─────────────────────────────────────────────────────────────
// VIDEO STREAM URL HELPER
// ─────────────────────────────────────────────────────────────

/**
 * Constructs the full stream URL for a given video_s3_key.
 * Pass this directly into react-player or a <video> src attribute.
 *
 * REMINDER: This uses video_s3_key — NOT session.id.
 * These are two different identifiers. See types/index.ts for details.
 */

export function getVideoStreamUrl(videoS3Key: string): string {
  return `http://127.0.0.1:8000/admin/stream/${videoS3Key}`;
}