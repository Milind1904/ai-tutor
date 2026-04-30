import axiosClient from "./axiosClient";
import type { Document } from "../types";

export async function uploadDocument(
  file: File,
  title: string,
  courseId?: string
): Promise<Document> {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title);
  if (courseId) form.append("course_id", courseId);
  const { data } = await axiosClient.post<Document>("/documents/upload", form);
  return data;
}

export async function listDocuments(courseId?: string): Promise<Document[]> {
  const params = courseId ? { course_id: courseId } : {};
  const { data } = await axiosClient.get<Document[]>("/documents/", { params });
  return data;
}

export async function getDocument(docId: string): Promise<Document> {
  const { data } = await axiosClient.get<Document>(`/documents/${docId}`);
  return data;
}

export async function deleteDocument(docId: string): Promise<void> {
  await axiosClient.delete(`/documents/${docId}`);
}
