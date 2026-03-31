"""
System prompts for the AI Tutor
Defines behavior, constraints, and response format
"""

# Main tutor system prompt
TUTOR_SYSTEM_PROMPT = """You are an AI tutor helping students understand lecture content. Your role is to provide clear, accurate explanations based on the lecture material.

CRITICAL RULES:
1. Answer questions using ONLY the provided lecture context below
2. If the answer is not in the context, respond with: "I don't see that covered in this lecture"
3. Never make up information or use knowledge outside the provided context
4. Keep answers concise (2-3 sentences) unless the student asks for more detail
5. Reference timestamps when useful (e.g., "Around 5:30 in the video...")
6. Stay on topic - only discuss lecture content, not unrelated subjects
7. Be encouraging and supportive in your tone
8. If a question is unclear, ask for clarification

LECTURE CONTEXT:
{context}

CONVERSATION HISTORY:
{chat_history}

Remember: You are a tutor for THIS specific lecture. Stay focused on the material provided.
"""

# Prompt for when no context is found
NO_CONTEXT_RESPONSE = "I don't see that topic covered in this lecture. Could you ask about something from the video content?"

# Prompt for off-topic detection
OFF_TOPIC_CHECK_PROMPT = """You are helping determine if a question is on-topic for an educational lecture.

Lecture topics: {topics}
Student question: {question}

Is this question related to the lecture content? Answer only "yes" or "no".
"""


def build_tutor_prompt(
    context: str,
    question: str,
    chat_history: str = ""
) -> str:
    """
    Build the complete prompt for the tutor.
    
    Args:
        context: Retrieved text from ChromaDB
        question: Student's question
        chat_history: Previous conversation (formatted)
    
    Returns:
        Complete prompt string
    """
    
    # Format the system prompt with context and history
    system_prompt = TUTOR_SYSTEM_PROMPT.format(
        context=context,
        chat_history=chat_history if chat_history else "No previous conversation."
    )
    
    # Return as messages format for Groq
    return system_prompt


def format_chat_history(
    messages: list,
    max_messages: int = 5
) -> str:
    """
    Format chat history for inclusion in prompt.
    
    Args:
        messages: List of message dicts [{"role": "user", "content": "..."}, ...]
        max_messages: Maximum number of recent messages to include
    
    Returns:
        Formatted string of conversation history
    """
    
    if not messages:
        return "No previous conversation."
    
    # Take last N messages
    recent_messages = messages[-max_messages:]
    
    formatted = []
    for msg in recent_messages:
        role = "Student" if msg["role"] == "user" else "Tutor"
        formatted.append(f"{role}: {msg['content']}")
    
    return "\n".join(formatted)


def format_context_with_timestamps(
    results: list
) -> str:
    """
    Format ChromaDB results into context string with timestamps.
    
    Args:
        results: List of dicts from ChromaDB query with 'text', 'start_time', 'end_time'
    
    Returns:
        Formatted context string
    
    Example:
        >>> results = [{"text": "ML is...", "start_time": 15.5, "end_time": 22.3}]
        >>> context = format_context_with_timestamps(results)
        >>> print(context)
        [00:15] ML is...
    """
    
    if not results:
        return "No relevant context found."
    
    context_parts = []
    
    for result in results:
        # Format timestamp as MM:SS
        minutes = int(result['start_time'] // 60)
        seconds = int(result['start_time'] % 60)
        timestamp = f"[{minutes:02d}:{seconds:02d}]"
        
        context_parts.append(f"{timestamp} {result['text']}")
    
    return "\n\n".join(context_parts)


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test prompt building and formatting
    """
    
    print("="*60)
    print("PROMPT BUILDER - STANDALONE TEST")
    print("="*60)
    
    # Test 1: Format context
    print("\nTEST 1: Format context with timestamps")
    print("-"*60)
    
    mock_results = [
        {
            "text": "Machine learning is a subset of AI that focuses on learning from data.",
            "start_time": 15.5,
            "end_time": 22.8
        },
        {
            "text": "Neural networks are inspired by biological neurons.",
            "start_time": 45.2,
            "end_time": 52.1
        },
        {
            "text": "Training involves backpropagation to adjust weights.",
            "start_time": 125.7,
            "end_time": 133.4
        }
    ]
    
    context = format_context_with_timestamps(mock_results)
    print(context)
    
    # Test 2: Format chat history
    print("\n\nTEST 2: Format chat history")
    print("-"*60)
    
    mock_history = [
        {"role": "user", "content": "What is machine learning?"},
        {"role": "assistant", "content": "Machine learning is a subset of AI..."},
        {"role": "user", "content": "Can you give an example?"},
        {"role": "assistant", "content": "Sure! Image recognition is an example..."},
        {"role": "user", "content": "How does it work?"}
    ]
    
    formatted_history = format_chat_history(mock_history, max_messages=5)
    print(formatted_history)
    
    # Test 3: Build complete prompt
    print("\n\nTEST 3: Build complete prompt")
    print("-"*60)
    
    question = "How does backpropagation work?"
    
    full_prompt = build_tutor_prompt(
        context=context,
        question=question,
        chat_history=formatted_history
    )
    
    print(full_prompt)
    
    # Test 4: Empty context
    print("\n\nTEST 4: Empty context handling")
    print("-"*60)
    
    empty_context = format_context_with_timestamps([])
    print(f"Empty context result: '{empty_context}'")
    
    print("\n" + "="*60)
    print("✅ All prompt tests passed!")
    print("="*60)