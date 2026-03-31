AI Assessments (Quizzes)

GET /quiz/generate/{session_id}

    Description: Triggers the AI Engine to dynamically generate a 10-question multiple-choice quiz.

    Response Format:

JSON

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

    Description: Submits answers and grades the quiz securely. The backend evaluates purely based on the integer indices.

    Payload:

JSON

{
  "session_id": "uuid-string",
  "answers": [
    {
      "question": "What is the main purpose of...?",
      "user_answer": 1,
      "correct_answer": 1
    }
  ]
}

    Response:

JSON

{
  "message": "Quiz graded and saved successfully!",
  "score": 8,
  "total": 10,
  "percentage": 80.0
}