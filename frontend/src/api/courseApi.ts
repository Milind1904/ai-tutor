// src/api/courseApi.ts
import axiosClient from "./axiosClient";
import type {
  Course,
  CreateCoursePayload,
  UpdateCoursePayload,
  Session,
  UploadResponse,
} from "../types";

export async function getCourses(): Promise<Course[]> {
  const { data } = await axiosClient.get<Course[]>("/courses/");
  return data;
}

export async function createCourse(payload: CreateCoursePayload): Promise<Course> {
  const { data } = await axiosClient.post<Course>("/courses/", payload);
  return data;
}

export async function updateCourse(
  id: string,
  payload: UpdateCoursePayload
): Promise<Course> {
  const { data } = await axiosClient.put<Course>(`/courses/${id}`, payload);
  return data;
}

export async function deleteCourse(id: string): Promise<void> {
  await axiosClient.delete(`/courses/${id}`);
}

export async function getSessionsByCourse(courseId: string): Promise<Session[]> {
  const { data } = await axiosClient.get<Session[]>(`/sessions/course/${courseId}`);
  return data;
}

export async function createSession(courseId: string, videoS3Key: string, title?: string): Promise<Session> {
  const { data } = await axiosClient.post<Session>("/sessions/", {
    course_id: courseId,
    video_url: videoS3Key,
    ...(title ? { title } : {}),
  });
  return data;
}

export async function getSessionById(sessionId: string): Promise<Session> {
  const { data } = await axiosClient.get<Session>(`/sessions/${sessionId}`);
  return data;
}

export async function deleteSession(sessionId: string): Promise<void> {
  await axiosClient.delete(`/sessions/${sessionId}`);
}

// Swagger shows {filename} not {video_s3_key} — same value, different name in backend
export function getVideoStreamUrl(videoS3Key: string): string {
  return `http://127.0.0.1:8000/admin/stream/${videoS3Key}`;
}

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