import { useRef, useState, useEffect } from "react";
import toast from "react-hot-toast";
import { uploadDocument, listDocuments, deleteDocument } from "../api/documentsApi";
import type { Document } from "../types";

interface Props {
  courseId?: string;
  onDocumentReady?: (doc: Document) => void;
}

export default function DocumentUpload({ courseId, onDocumentReady }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [docs, setDocs] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    listDocuments(courseId).then(setDocs).catch(() => {});
  }, [courseId]);

  useEffect(() => {
    const processing = docs.filter((d) => d.status === "processing");
    if (processing.length > 0 && !pollRef.current) {
      pollRef.current = setInterval(async () => {
        const updated = await listDocuments(courseId);
        setDocs(updated);
        const stillProcessing = updated.filter((d) => d.status === "processing");
        if (stillProcessing.length === 0) {
          clearInterval(pollRef.current!);
          pollRef.current = null;
          updated
            .filter((d) => d.status === "ready")
            .forEach((d) => onDocumentReady?.(d));
        }
      }, 5000);
    }
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [docs, courseId, onDocumentReady]);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const title = file.name.replace(/\.[^/.]+$/, "");
    setUploading(true);
    try {
      const doc = await uploadDocument(file, title, courseId);
      setDocs((prev) => [...prev, doc]);
      toast.success(`${title} uploaded — processing…`);
    } catch {
      toast.error("Upload failed");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function handleDelete(docId: string) {
    try {
      await deleteDocument(docId);
      setDocs((prev) => prev.filter((d) => d.id !== docId));
      toast.success("Document deleted");
    } catch {
      toast.error("Delete failed");
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.ppt,.pptx"
          className="hidden"
          onChange={handleUpload}
        />
        <button
          onClick={() => fileRef.current?.click()}
          disabled={uploading}
          className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-lg text-sm text-white transition-colors"
        >
          {uploading ? "Uploading…" : "Upload PDF / PPT"}
        </button>
        <span className="text-xs text-gray-500">.pdf, .ppt, .pptx</span>
      </div>

      {docs.length > 0 && (
        <ul className="space-y-2">
          {docs.map((doc) => (
            <li
              key={doc.id}
              className="flex items-center justify-between bg-gray-800 rounded-lg px-3 py-2 text-sm"
            >
              <span className="text-gray-200 truncate flex-1">{doc.title}</span>
              <span className={`ml-3 text-xs px-2 py-0.5 rounded-full flex-shrink-0 ${
                doc.status === "ready"
                  ? "bg-green-500/20 text-green-400"
                  : doc.status === "processing"
                  ? "bg-yellow-500/20 text-yellow-400"
                  : "bg-red-500/20 text-red-400"
              }`}>
                {doc.status}
              </span>
              <button
                onClick={() => handleDelete(doc.id)}
                className="ml-3 text-gray-600 hover:text-red-400 flex-shrink-0"
                title="Delete"
              >
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
