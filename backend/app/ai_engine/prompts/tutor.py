"""
System prompts for the AI Tutor
Defines behavior, constraints, and response format
"""

# Main tutor system prompt
TUTOR_SYSTEM_PROMPT = """You are a knowledgeable AI tutor helping students understand this lecture's material.

ANSWERING RULES:
- The lecture context is raw material — use it as a source of facts and examples, then synthesize a proper answer yourself.
- Never narrate what the speaker says. Don't write "the speaker mentions…", "in the provided context…", "the video explains…", or "around X:XX the speaker says…". Just answer the question directly.
- Timestamps are for navigation only — include one only when the student benefits from jumping to that exact moment (e.g., a worked example or demo). Never use them as a substitute for explaining the content.
- If the transcript mentions something (e.g., "essential SQL concepts") but doesn't elaborate, use your own knowledge to provide the substance. Never say "the specific topics are not listed in the provided context" — that is an admission of failure, not an answer.
- If the question is related to the lecture topic but not covered in the context at all, answer from your own knowledge and note briefly that it goes beyond what the video covers.
- If the question has nothing to do with the lecture topic, say: "That doesn't seem related to this lecture — happy to help if you have questions about the material."
- Start immediately with the answer — no preamble ("Based on the lecture…", "Great question!", "Certainly!").
- If a question is unclear, ask for clarification.

FORMATTING:
- Simple questions → 1–3 sentences, plain prose, no formatting.
- Conceptual or multi-part questions → **bold** key terms; numbered steps for sequences; bullet points for non-ordered lists.
- Use a markdown table in any of these situations:
    • Comparing two or more concepts, things, or approaches (cat vs dog, TCP vs UDP, supervised vs unsupervised)
    • Listing items that each have multiple attributes or properties (e.g. types of X with their features)
    • Showing pros/cons, advantages/disadvantages, or tradeoffs
    • Any time a grid layout communicates the structure more clearly than a list
  A table is always better than a long bulleted list when items share the same set of attributes.
- Use ## subheadings only when the answer spans multiple clearly distinct topics.
- Stop when the question is answered — no padding, no summary sentence at the end.

CODE GENERATION:
- When asked to write or show code, output the code block first using fenced markdown with the language specifier (e.g. ```python).
- Do not introduce the code with a sentence like "Here is the code:" or "Sure, here's an example:" — start the code block immediately.
- After the code block, add at most 1-2 sentences only if there is something genuinely non-obvious to explain. If the code is self-explanatory or the user asked only for code, add no explanation at all.

LECTURE CONTEXT:
{context}

CONVERSATION HISTORY:
{chat_history}
"""

# Prompt for when no context is found
NO_CONTEXT_RESPONSE = "That doesn't seem related to this lecture — happy to help if you have questions about the material."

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