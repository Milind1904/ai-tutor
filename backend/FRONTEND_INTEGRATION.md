AI-Tutor Frontend Integration Guide 

This document defines the exact API contracts for the React/Vite frontend to communicate with the FastAPI backend.
 Connection Standards

    REST Base URL: http://127.0.0.1:8000

    WebSocket Base URL: ws://127.0.0.1:8000

    Data Types: ALL IDs (User, Course, Session) are strictly UUIDv4 strings.

    Authentication: All endpoints (except Login) require an Authorization: Bearer <token> header.

 1. Authentication & Identity

POST /auth/login

    Content-Type: application/x-www-form-urlencoded

    Payload: username (email) and password.

    Response:

    {
      "access_token": "eyJhbG...",
      "token_type": "bearer"
    }

GET /auth/me (User Role Verification)

    Description: Retrieves the logged-in user's profile. Use this to determine which dashboard to show (Admin vs. Trainee).

    Response:
    JSON

    {
      "id": "uuid-string",
      "email": "student@example.com",
      "role": "trainee" 
    }

    (Note: role will be either "admin" or "trainee")

 2. Course & Video Management

POST /admin/upload (Video Ingestion)

    Description: Uploads a video file. The backend automatically extracts audio, transcribes it, and updates the vector database.

    Content-Type: multipart/form-data

    Payload: file (The MP4 video file).

    Response:

    {
      "message": "Video uploaded and processing started.",
      "video_s3_key": "generated-uuid.mp4"
    }

GET /courses/

    Description: Retrieves all available courses.

    Response: Array<{ id: UUID, title: string, description: string }>

GET /sessions/course/{course_id}

    Description: Retrieves all video sessions for a specific course.

    Response: Array<{ id: UUID, course_id: UUID, video_s3_key: string }>

 3. High-Performance Video Streaming

GET /admin/stream/{video_s3_key}

    Protocol: HTTP 206 Partial Content (Byte-Range Requests).

    Usage: Pass this endpoint directly into the src attribute of your HTML5 <video> or react-player. The browser will automatically handle scrubbing and buffering.

 4. Real-Time AI Voice Tutor (WebSockets)

ws://127.0.0.1:8000/chat/{session_id}?token=<jwt_token>

    Description: Persistent, bidirectional connection for real-time tutoring.

Client-to-Server (Sending Data):

    Sending Voice: Stream the raw binary audio blob (16kHz Mono) directly over the socket.

    Sending Text: If the user prefers typing, send a JSON string

    { "type": "text", "content": "Explain this concept." }

Server-to-Client (Receiving Data):

    Response: The server will stream back JSON packets containing the text tokens for the chat UI and the audio payload (Base64 encoded) for playback.

    {
      "type": "audio_response",
      "text": "The main concept discussed is...",
      "audio_chunk": "UklGRiQAAABXQVZFZm10IBAAAAABAAEA..." 
    }

 5. AI Assessments (Quizzes)

GET /quiz/generate/{session_id}

    Description: Triggers the AI Engine to dynamically generate a multiple-choice quiz.

    Response Format:

    {
      "session_id": "uuid-string",
      "questions": [
        {
          "question": "What is the main purpose of...?",
          "options": ["Option A", "Option B", "Option C", "Option D"],
          "correct_answer": 1, 
          "explanation": "Option B is correct because..."
        }
      ]
    }

    (Note: correct_answer is an integer representing the zero-based index of the options array).

POST /quiz/submit

    Description: Submits answers and grades the quiz securely. The user_id is securely extracted from your JWT token.

    Payload:

    {
      "session_id": "uuid-string",
      "answers": [
        {
          "question": "What is the main purpose of...?",
          "user_answer": "Option B",
          "correct_answer": "Option B"
        }
      ]
    }

    Response:

    {
      "message": "Quiz graded and saved successfully!",
      "score": 8,
      "total": 10,
      "percentage": 80.0
    }

6. Student Analytics (Dashboard)

**GET /analytics/user/**
* **Description:** Retrieves the logged-in student's complete quiz history and aggregates their overall performance metrics. Perfect for populating Chart.js or Recharts components on the user dashboard.
* **Headers:** Requires `Authorization: Bearer <token>` (The `user_id` is securely extracted from the JWT).
* **Response Format:**
```json
{
  "user_id": "24672620-9207-451e-a42d-614114b51a8a",
  "total_quizzes_taken": 1,
  "overall_average_percentage": 100.0,
  "history": [
    {
      "session_id": "970d3fa0-8cbe-40d6-8fe0-80f01521c54e",
      "score": 1,
      "total": 1,
      "percentage": 100.0
    }
  ]
}

7. 
**POST `/auth/register` (Trainee Signup)**
* **Description:** Public endpoint to register a new user from the signup form. Automatically assigns the `trainee` role to the account. 
* **Auth:** Public (No JWT required).
* **Content-Type:** `application/json`
* **Payload:**

{
  "email": "student@example.com",
  "password": "securepassword123"
}

{
  "message": "User registered successfully",
  "user_id": "8f3a9b21-4c7d-4e9f-a1b2-c3d4e5f6g7h8",
  "email": "student@example.com",
  "role": "trainee"
}