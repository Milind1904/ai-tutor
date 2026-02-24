# AI Tutor: Frontend Integration Guide

Welcome to the backend! This document outlines the core REST APIs and real-time WebSocket connections required to build the UI for the AI Tutor.

## Base URLs
* **REST API:** `http://127.0.0.1:8000`
* **WebSocket:** `ws://127.0.0.1:8000`

---

## 1. Video Streaming (HTTP 206 Partial Content)
The backend supports instant video playback and scrubbing without buffering via byte-range requests.

* **Endpoint:** `GET /videos/{session_id}` *(Update path based on standard router)*
* **Usage:** Simply pass this URL directly into the `src` attribute of your HTML5 `<video>` tag. The browser will automatically handle the HTTP 206 Partial Content headers.

---

## 2. Interactive AI Chat (WebSockets)
This is a persistent, bidirectional connection for the AI Tutor. It supports both text messaging and voice interactions (audio blobs).

* **Endpoint:** `ws://127.0.0.1:8000/chat/{session_id}`
* **Connection:** Standard WebSocket API.
* **Sending Text:** Send a standard JSON string.
    ```javascript
    socket.send(JSON.stringify({ "text": "What is the main topic of this video?" }));

* **Receiving Responses:** The server will stream back JSON objects containing the text and hex-encoded audio sentence-by-sentence.
    ```javascript
    // Example response payload:
    {
      "text": "Celia is freaked out by the robot hand.",
      "audio": "fffb90440000..." // Hex string of the MP3/WAV chunk
    }
    ```
    ```
* **Sending Voice:** Send a raw binary audio blob directly from the browser's MediaRecorder API.
    ```javascript
    // Example: sending raw audio bytes
    socket.send(audioBlob); 
    ```
* **Receiving Responses:** The server will stream back raw text strings containing the AI's response.

---

## 3. Quiz Generation (RAG AI)
Dynamically generates 3 multiple-choice questions based on the video's transcript.

* **Endpoint:** `GET /quiz/generate/{session_id}`
* **Response:**
    ```json
    {
      "session_id": "c0ca1616-b5ae-4bd4-9a71-f4331f7b2efe",
      "quiz": [
        {
          "question": "What color is the sky?",
          "options": ["Red", "Blue", "Green", "Yellow"],
          "answer": "Blue"
        }
      ]
    }
    ```

---

## 4. Quiz Grading
Submits the student's answers, calculates the grade, and stores it in the PostgreSQL database.

* **Endpoint:** `POST /quiz/submit`
* **Headers:** `Content-Type: application/json`
* **Request Body:**
    ```json
    {
      "session_id": "c0ca1616-b5ae-4bd4-9a71-f4331f7b2efe",
      "user_id": 1,
      "answers": [
        {
          "question": "What color is the sky?",
          "user_answer": "Red",
          "correct_answer": "Blue"
        }
      ]
    }
    ```
* **Response:**
    ```json
    {
      "message": "Quiz graded and saved successfully!",
      "result_id": 1,
      "score": 0,
      "total": 1,
      "percentage": 0.0
    }
    ```
