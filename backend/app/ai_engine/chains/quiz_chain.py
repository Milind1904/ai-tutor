"""
Quiz Chain - Generate multiple-choice quizzes from lecture content
Uses RAG retrieval + LLM to create contextually relevant questions

Usage:
    from chains.quiz_chain import QuizChain
    quiz_chain = QuizChain()
    quiz = quiz_chain.generate_quiz("session_001", num_questions=5)
"""

import os
import time
import json
import logging
from typing import List, Dict, Any, Optional, Union
from groq import Groq
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from ingestion.embedder import query_session

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from app.core.config import settings

# Configuration
DEFAULT_MODEL = settings.GROQ_MODEL
DEFAULT_TEMPERATURE = 0.7  # Higher for more creative questions
DEFAULT_MAX_RETRIES = 3


class QuizChain:
    """
    Generate multiple-choice quizzes from lecture content.
    
    Uses semantic search to find diverse content chunks,
    then generates contextually relevant MCQ questions.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL,
        temperature: float = DEFAULT_TEMPERATURE
    ):
        """
        Initialize quiz chain.
        
        Args:
            api_key: Groq API key (reads from env if None)
            model: LLM model to use
            temperature: Response randomness (0.5-1.0 recommended)
        """
        
        self.api_key = api_key or settings.GROQ_API_KEY
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not set!")
        
        self.client = Groq(api_key=self.api_key)
        self.model = model
        self.temperature = temperature
        
        logger.info(f"Quiz chain initialized with model: {model}")
    
    def _retrieve_content_for_quiz(
        self,
        session_id: Union[str, List[str]],
        num_chunks: int = 10
    ) -> str:
        """
        Retrieve diverse content chunks for quiz generation.
        
        Uses multiple broad queries to get diverse content coverage.
        
        Args:
            session_id: Which lecture session
            num_chunks: Number of chunks to retrieve
        
        Returns:
            Combined context string
        """
        
        session_ids = [session_id] if isinstance(session_id, str) else session_id
        logger.info(f"Retrieving content for quiz from sessions: {session_ids}")
        
        # Use broad queries to get diverse content
        broad_queries = [
            "main concepts and key points",
            "important definitions and explanations",
            "examples and applications"
        ]
        
        all_results = []
        chunks_per_query = num_chunks // len(broad_queries)
        
        for key in session_ids:
            for query in broad_queries:
                try:
                    results = query_session(
                        query,
                        key,
                        n_results=chunks_per_query
                    )
                    all_results.extend(results)
                except Exception as e:
                    logger.warning(f"Query failed for {key}: {query} - {e}")
        
        # Deduplicate and combine
        seen_texts = set()
        unique_results = []
        
        for result in all_results:
            if result['text'] not in seen_texts:
                seen_texts.add(result['text'])
                unique_results.append(result)
        
        # Format as context
        context_parts = []
        for result in unique_results[:num_chunks]:
            start_time = result.get('start_time') or 0
            minutes = int(start_time // 60)
            seconds = int(start_time % 60)
            timestamp = f"[{minutes:02d}:{seconds:02d}]"
            context_parts.append(f"{timestamp} {result.get('text', '')}")
        
        context = "\n\n".join(context_parts)
        
        logger.info(f"Retrieved {len(unique_results)} unique chunks")
        
        return context
    
    def _build_quiz_prompt(
        self,
        context: str,
        num_questions: int,
        difficulty: str = "medium"
    ) -> str:
        """
        Build prompt for quiz generation.
        
        Args:
            context: Retrieved lecture content
            num_questions: Number of questions to generate
            difficulty: easy, medium, or hard
        
        Returns:
            Formatted prompt string
        """
        
        difficulty_instructions = {
            "easy": "Focus on basic concepts and definitions. Questions should test recall and understanding.",
            "medium": "Mix of conceptual understanding and application. Require some analysis.",
            "hard": "Deep understanding and application. May require synthesis of multiple concepts."
        }
        
        instruction = difficulty_instructions.get(difficulty, difficulty_instructions["medium"])
        
        prompt = f"""You are an expert quiz generator for educational content. Generate {num_questions} multiple-choice questions based on the lecture content below.

LECTURE CONTENT:
{context}

REQUIREMENTS:
1. Generate EXACTLY {num_questions} questions
2. Each question must have 4 options (A, B, C, D)
3. Only ONE option should be correct
4. Questions should be {difficulty} difficulty: {instruction}
5. Base questions ONLY on the provided lecture content
6. Include a brief explanation for each correct answer
7. Make distractors (wrong answers) plausible but clearly incorrect
8. Vary question types (definitions, applications, comparisons, etc.)

OUTPUT FORMAT (JSON ONLY, NO OTHER TEXT):
{{
  "questions": [
    {{
      "question": "What is the main purpose of...?",
      "options": [
        "Option A text",
        "Option B text",
        "Option C text",
        "Option D text"
      ],
      "correct_answer": 1,
      "explanation": "Option B is correct because..."
    }}
  ]
}}

CRITICAL: Output ONLY valid JSON. No markdown, no code blocks, no other text.
"""
        
        return prompt
    
    def _parse_quiz_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse and validate quiz JSON response.
        
        Args:
            response_text: Raw LLM response
        
        Returns:
            Validated quiz dictionary
        
        Raises:
            ValueError: If response is invalid
        """
        
        # Remove markdown code blocks if present
        cleaned = response_text.strip()
        
        if cleaned.startswith("```json"):
            cleaned = cleaned.replace("```json", "").replace("```", "").strip()
        elif cleaned.startswith("```"):
            cleaned = cleaned.replace("```", "").strip()
        
        # Try to parse JSON
        try:
            quiz_data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response: {e}")
        
        # Validate structure
        if "questions" not in quiz_data:
            raise ValueError("Response missing 'questions' field")
        
        questions = quiz_data["questions"]
        
        if not isinstance(questions, list):
            raise ValueError("'questions' must be a list")
        
        if len(questions) == 0:
            raise ValueError("No questions generated")
        
        # Validate each question
        for i, q in enumerate(questions):
            # Required fields
            required_fields = ["question", "options", "correct_answer"]
            for field in required_fields:
                if field not in q:
                    raise ValueError(f"Question {i+1} missing '{field}' field")
            
            # Validate options
            if not isinstance(q["options"], list):
                raise ValueError(f"Question {i+1} options must be a list")
            
            if len(q["options"]) != 4:
                raise ValueError(f"Question {i+1} must have exactly 4 options, got {len(q['options'])}")
            
            # Validate correct_answer
            if not isinstance(q["correct_answer"], int):
                raise ValueError(f"Question {i+1} correct_answer must be an integer")
            
            if q["correct_answer"] < 0 or q["correct_answer"] >= len(q["options"]):
                raise ValueError(f"Question {i+1} correct_answer index out of range")
            
            # Explanation is optional but recommended
            if "explanation" not in q:
                q["explanation"] = ""  # Add empty explanation if missing
        
        return quiz_data
    
    def generate_quiz(
        self,
        session_id: Union[str, List[str]],
        num_questions: int = 5,
        difficulty: str = "medium",
        topic_focus: str = "",
        max_retries: int = DEFAULT_MAX_RETRIES
    ) -> Dict[str, Any]:
        """
        Generate a quiz from lecture content.
        
        Args:
            session_id: Which lecture session, or a list of chroma keys
            num_questions: Number of questions (1-10 recommended)
            difficulty: easy, medium, or hard
            max_retries: Number of retry attempts if generation fails
        
        Returns:
            Dictionary with:
            {
                "session_id": "session_001",
                "num_questions": 5,
                "difficulty": "medium",
                "questions": [...],
                "generation_time": 2.5
            }
        
        Example:
            >>> quiz = chain.generate_quiz("session_001", num_questions=5)
            >>> for q in quiz["questions"]:
            ...     print(q["question"])
        """
        
        logger.info(f"Generating quiz: {num_questions} questions, difficulty={difficulty}")
        
        start_time = time.time()
        
        # Step 1: Retrieve content
        logger.info("Step 1/2: Retrieving content...")
        
        context = self._retrieve_content_for_quiz(session_id, num_chunks=10)

        if topic_focus:
            session_ids = [session_id] if isinstance(session_id, str) else session_id
            focused = []
            for key in session_ids:
                try:
                    focused.extend(query_session(topic_focus, key, n_results=5))
                except Exception as e:
                    logger.warning(f"Focused query failed for {key}: {e}")
            focused_texts = "\n\n".join(r.get("text", "") for r in focused)
            context = focused_texts + "\n\n" + context

        if not context or len(context) < 100:
            raise ValueError(f"Insufficient content in session: {session_id}")
        
        # Step 2: Generate quiz with retries
        logger.info("Step 2/2: Generating questions...")
        
        prompt = self._build_quiz_prompt(context, num_questions, difficulty)
        
        quiz_data = None
        last_error = None
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Generation attempt {attempt + 1}/{max_retries}")
                
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert quiz generator. Output ONLY valid JSON."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=self.temperature,
                    max_tokens=2000
                )
                
                response_text = response.choices[0].message.content
                
                # Parse and validate
                quiz_data = self._parse_quiz_response(response_text)
                
                # Success!
                logger.info(f"✅ Quiz generated successfully on attempt {attempt + 1}")
                break
                
            except (json.JSONDecodeError, ValueError) as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                
                if attempt < max_retries - 1:
                    logger.info("Retrying...")
                    time.sleep(1)  # Brief delay before retry
        
        if quiz_data is None:
            raise RuntimeError(f"Failed to generate valid quiz after {max_retries} attempts. Last error: {last_error}")
        
        # Add metadata
        generation_time = time.time() - start_time
        
        result = {
            "session_id": session_id,
            "num_questions": len(quiz_data["questions"]),
            "difficulty": difficulty,
            "questions": quiz_data["questions"],
            "generation_time": round(generation_time, 2)
        }
        
        logger.info(f"Quiz generation complete in {generation_time:.2f}s")
        
        return result


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test quiz generation with pre-ingested session
    """
    
    print("="*70)
    print("QUIZ CHAIN - STANDALONE TEST")
    print("="*70)
    
    # Use the test session from Week 2
    test_session = "test_session_video_001"
    
    try:
        # Initialize quiz chain
        print(f"\nInitializing quiz chain...")
        quiz_chain = QuizChain()
        
        # Test 1: Generate easy quiz
        print("\n" + "="*70)
        print("TEST 1: Easy Quiz (3 questions)")
        print("="*70)
        
        quiz = quiz_chain.generate_quiz(
            session_id=test_session,
            num_questions=3,
            difficulty="easy"
        )
        
        print(f"\n📊 Generated {quiz['num_questions']} questions in {quiz['generation_time']:.2f}s")
        print(f"Difficulty: {quiz['difficulty']}")
        
        for i, q in enumerate(quiz["questions"], 1):
            print(f"\n{'='*70}")
            print(f"Question {i}: {q['question']}")
            print(f"{'='*70}")
            for j, option in enumerate(q["options"]):
                marker = "✓" if j == q["correct_answer"] else " "
                print(f"  [{marker}] {chr(65+j)}. {option}")
            print(f"\nExplanation: {q['explanation']}")
        
        # Test 2: Generate medium quiz
        print("\n" + "="*70)
        print("TEST 2: Medium Quiz (5 questions)")
        print("="*70)
        
        quiz = quiz_chain.generate_quiz(
            session_id=test_session,
            num_questions=5,
            difficulty="medium"
        )
        
        print(f"\n📊 Generated {quiz['num_questions']} questions in {quiz['generation_time']:.2f}s")
        
        # Show just the questions
        for i, q in enumerate(quiz["questions"], 1):
            print(f"\n{i}. {q['question']}")
            print(f"   Correct: {chr(65 + q['correct_answer'])}. {q['options'][q['correct_answer']]}")
        
        # Save quiz to file
        output_file = "sample_data/sample_quiz.json"
        with open(output_file, "w") as f:
            json.dump(quiz, f, indent=2)
        
        print(f"\n💾 Quiz saved to: {output_file}")
        
        print("\n" + "="*70)
        print("✅ Quiz generation test complete!")
        print("="*70)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
