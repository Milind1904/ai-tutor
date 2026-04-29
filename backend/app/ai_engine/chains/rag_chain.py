"""
RAG Chain - Retrieval-Augmented Generation for Q&A
Combines ChromaDB retrieval + Groq LLM for question answering

Usage:
    from chains.rag_chain import generate_answer
    answer = generate_answer("What is machine learning?", "session_001")
"""

import os
import time
import logging
from typing import List, Dict, Any, Optional
from groq import Groq

# Import our modules
import sys
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from ingestion.embedder import query_session
from prompts.tutor import (
    build_tutor_prompt,
    format_chat_history,
    format_context_with_timestamps,
    NO_CONTEXT_RESPONSE
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from app.core.config import settings

# Configuration
DEFAULT_MODEL = settings.GROQ_MODEL
DEFAULT_TEMPERATURE = 0.4  # Balanced: factual but enough flexibility for formatting decisions
DEFAULT_MAX_TOKENS = 1000
DEFAULT_N_RESULTS = 5  # Chunks to retrieve


class RAGChain:
    """
    RAG chain for question answering on lecture content.
    
    Combines:
    - ChromaDB for context retrieval
    - Groq (Llama 3.1) for answer generation
    - Custom prompts for tutor behavior
    """
    
    def __init__(
        self,
        api_key: str = None,
        model: str = DEFAULT_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS
    ):
        """
        Initialize RAG chain.
        
        Args:
            api_key: Groq API key (if None, reads from GROQ_API_KEY env var)
            model: LLM model to use
            temperature: Response randomness (0-1)
            max_tokens: Maximum response length
        """
        
        # Get API key
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not set!")
        
        # Initialize Groq client
        self.client = Groq(api_key=self.api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        logger.info(f"RAG Chain initialized with model: {model}")
    
    def retrieve_context(
        self,
        query: str,
        session_id: str,
        n_results: int = DEFAULT_N_RESULTS
    ) -> tuple[List[Dict[str, Any]], str]:
        """
        Retrieve relevant context from ChromaDB.
        
        Args:
            query: User's question
            session_id: Which lecture to search
            n_results: Number of chunks to retrieve
        
        Returns:
            (results_list, formatted_context_string)
        """
        
        logger.info(f"Retrieving context for: {query[:50]}...")
        
        start = time.time()
        
        # Query ChromaDB
        results = query_session(query, session_id, n_results=n_results)
        
        elapsed = time.time() - start
        
        logger.info(f"Retrieved {len(results)} chunks in {elapsed*1000:.1f}ms")
        
        if results:
            avg_distance = sum(r['distance'] for r in results) / len(results)
            logger.info(f"Average relevance score: {avg_distance:.4f} (best: {results[0]['distance']:.4f})")

        # Format context with timestamps
        context = format_context_with_timestamps(results)

        return results, context
    
    def generate_answer(
        self,
        query: str,
        session_id: str,
        chat_history: List[Dict[str, str]] = None,
        n_results: int = DEFAULT_N_RESULTS
    ) -> Dict[str, Any]:
        """
        Generate answer using RAG.
        
        Args:
            query: User's question
            session_id: Which lecture
            chat_history: Previous conversation messages
            n_results: Chunks to retrieve
        
        Returns:
            Dictionary with:
            {
                "answer": "The AI's response",
                "context": "Retrieved context",
                "retrieval_time": 0.015,
                "llm_time": 0.42,
                "total_time": 0.435,
                "chunks_used": 3
            }
        """
        
        start_total = time.time()
        
        # Step 1: Retrieve context
        results, context = self.retrieve_context(query, session_id, n_results)
        retrieval_time = time.time() - start_total
        
        # Check if we found relevant context
        if not results or context == "No relevant context found.":
            return {
                "answer": NO_CONTEXT_RESPONSE,
                "context": "",
                "retrieval_time": retrieval_time,
                "llm_time": 0,
                "total_time": retrieval_time,
                "chunks_used": 0
            }
        
        # Step 2: Format chat history
        formatted_history = format_chat_history(chat_history or [])
        
        # Step 3: Build prompt
        system_prompt = build_tutor_prompt(
            context=context,
            question=query,
            chat_history=formatted_history
        )
        
        # Step 4: Call LLM
        logger.info("Calling LLM...")
        start_llm = time.time()
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            answer = response.choices[0].message.content
            llm_time = time.time() - start_llm
            
            logger.info(f"LLM response in {llm_time:.2f}s")
            
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise
        
        total_time = time.time() - start_total
        
        return {
            "answer": answer,
            "context": context,
            "retrieval_time": retrieval_time,
            "llm_time": llm_time,
            "total_time": total_time,
            "chunks_used": len(results),
            "results": results  # Include for debugging
        }
    
    def generate_answer_streaming(
        self,
        query: str,
        session_id: str,
        chat_history: List[Dict[str, str]] = None,
        n_results: int = DEFAULT_N_RESULTS
    ):
        """
        Generate answer with streaming (token-by-token).
        
        Yields chunks of text as they arrive from LLM.
        
        Args:
            query: User's question
            session_id: Which lecture
            chat_history: Previous messages
            n_results: Chunks to retrieve
        
        Yields:
            Text chunks as they arrive
        """
        
        # Retrieve context
        results, context = self.retrieve_context(query, session_id, n_results)
        
        if not results:
            yield NO_CONTEXT_RESPONSE
            return
        
        # Format and build prompt
        formatted_history = format_chat_history(chat_history or [])
        system_prompt = build_tutor_prompt(context, query, formatted_history)
        
        # Stream from LLM
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        
        except Exception as e:
            logger.error(f"Streaming failed: {e}")
            yield f"Error: {str(e)}"


# ============ CONVENIENCE FUNCTIONS ============

def generate_answer(
    query: str,
    session_id: str,
    chat_history: List[Dict[str, str]] = None,
    **kwargs
) -> str:
    """
    Convenience function for simple question answering.
    
    Args:
        query: User's question
        session_id: Which lecture
        chat_history: Previous conversation
        **kwargs: Additional arguments for RAGChain
    
    Returns:
        Answer string
    
    Example:
        >>> answer = generate_answer("What is ML?", "session_001")
        >>> print(answer)
    """
    
    chain = RAGChain(**kwargs)
    result = chain.generate_answer(query, session_id, chat_history)
    return result["answer"]


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test RAG chain with the OnePlus video we ingested in Week 2
    """
    
    print("="*60)
    print("RAG CHAIN - STANDALONE TEST")
    print("="*60)
    
    # Session ID from our Week 2 ingestion test
    test_session = "test_session_video_001"
    
    # Initialize RAG chain
    print(f"\nInitializing RAG chain...")
    print(f"Session: {test_session}")
    
    try:
        chain = RAGChain()
        
        # Test queries about the OnePlus video
        test_queries = [
            "What phone is being reviewed in this video?",
            "How is the battery life described?",
            "What does the reviewer say about the camera?",
            "Tell me about quantum computing"  # Off-topic test
        ]
        
        for i, query in enumerate(test_queries, 1):
            print("\n" + "="*60)
            print(f"QUERY {i}: {query}")
            print("="*60)
            
            result = chain.generate_answer(
                query=query,
                session_id=test_session,
                n_results=2  # Use 2 chunks for faster test
            )
            
            print(f"\n📊 Metrics:")
            print(f"  Retrieval: {result['retrieval_time']*1000:.1f}ms")
            print(f"  LLM: {result['llm_time']*1000:.1f}ms")
            print(f"  Total: {result['total_time']*1000:.1f}ms")
            print(f"  Chunks used: {result['chunks_used']}")
            
            print(f"\n💬 Answer:")
            print(result['answer'])
            
            if result.get('context'):
                print(f"\n📝 Context Used:")
                print(result['context'][:200] + "...")
        
        # Test 2: Conversation with memory
        print("\n" + "="*60)
        print("TEST: Conversation with Memory")
        print("="*60)
        
        conversation = [
            {"role": "user", "content": "What phone is this review about?"},
        ]
        
        # First message
        print("\nUser: What phone is this review about?")
        result1 = chain.generate_answer(
            "What phone is this review about?",
            test_session,
            chat_history=[]
        )
        print(f"Tutor: {result1['answer']}")
        
        conversation.append({"role": "assistant", "content": result1['answer']})
        conversation.append({"role": "user", "content": "What are its best features?"})
        
        # Follow-up with memory
        print("\nUser: What are its best features?")
        result2 = chain.generate_answer(
            "What are its best features?",
            test_session,
            chat_history=conversation
        )
        print(f"Tutor: {result2['answer']}")
        
        print("\n" + "="*60)
        print("✅ RAG Chain tests complete!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()