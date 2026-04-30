# Session Log — 2026-04-30 — Document Upload 422 After Pipeline Overhaul

## Context

After the session modes overhaul, document upload was tested from the admin side for a newly created course.

The course creation request succeeded, and listing documents for the course worked, but document upload failed.

## Observed Behavior

Backend logs:

```text
POST /courses/ HTTP/1.1" 200 OK
OPTIONS /documents/?course_id=8d198144-c90d-4d51-b9d0-521e21063c19 HTTP/1.1" 200 OK
GET /documents/?course_id=8d198144-c90d-4d51-b9d0-521e21063c19 HTTP/1.1" 200 OK
OPTIONS /documents/upload HTTP/1.1" 200 OK
POST /documents/upload HTTP/1.1" 422 Unprocessable Entity
POST /documents/upload HTTP/1.1" 422 Unprocessable Entity
POST /documents/upload HTTP/1.1" 422 Unprocessable Entity
```

The request reaches the backend route, but FastAPI rejects the payload validation before the document task starts.

No document processing logs appear, which means execution likely does not enter the main body of `upload_document()`.

## Endpoint Contract

`backend/app/api/documents.py` defines:

```python
@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    course_id: Optional[str] = Form(None),
    ...
):
```

The backend expects a multipart form request with:

- `file` — required
- `title` — required
- `course_id` — optional

Accepted extensions:

- `.pdf`
- `.ppt`
- `.pptx`

## Likely Cause

The frontend upload code correctly builds `FormData`:

```ts
const form = new FormData();
form.append("file", file);
form.append("title", title);
if (courseId) form.append("course_id", courseId);
```

Relevant file:

- `frontend/src/api/documentsApi.ts`

But the shared Axios client sets a global JSON content type:

```ts
headers: {
  "Content-Type": "application/json",
}
```

Relevant file:

- `frontend/src/api/axiosClient.ts`

For file uploads, the browser/Axios should send `multipart/form-data` with a generated boundary. Forcing `application/json` can cause FastAPI to see missing form fields and return `422 Unprocessable Entity`.

## Files Involved

- `backend/app/api/documents.py`
- `frontend/src/api/documentsApi.ts`
- `frontend/src/components/DocumentUpload.tsx`
- `frontend/src/api/axiosClient.ts`

## Fix Direction Later

Do not force JSON content type for `FormData` uploads.

Possible fix:

```ts
const { data } = await axiosClient.post<Document>("/documents/upload", form, {
  headers: {
    "Content-Type": "multipart/form-data",
  },
});
```

Or better, remove the global default `Content-Type: application/json` from the shared Axios client and let Axios infer it per request body.

For confirmation, capture the actual FastAPI 422 response body in the browser network tab. If the response mentions missing `file` or `title`, that confirms the multipart/form parsing issue.
