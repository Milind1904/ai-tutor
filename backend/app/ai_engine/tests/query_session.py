"""
Interactive text-based Q&A with your ingested video
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from chains.rag_chain import RAGChain

def interactive_query(session_id: str):
    """Interactive Q&A session"""
    
    print("="*70)
    print(f"RAG Q&A - Session: {session_id}")
    print("="*70)
    print("Type your questions (or 'quit' to exit)\n")
    
    rag = RAGChain()
    chat_history = []
    
    while True:
        # Get user input
        query = input("\n🎓 You: ").strip()
        
        if query.lower() in ['quit', 'exit', 'q']:
            print("\nGoodbye!")
            break
        
        if not query:
            continue
        
        # Generate answer
        print("\n🤖 AI Tutor: ", end='', flush=True)
        
        result = rag.generate_answer(
            query=query,
            session_id=session_id,
            chat_history=chat_history
        )
        
        print(result['answer'])
        print(f"\n⏱️  ({result['total_time']:.2f}s, {result['chunks_used']} chunks)")
        
        # Update history
        chat_history.append({"role": "user", "content": query})
        chat_history.append({"role": "assistant", "content": result['answer']})

if __name__ == "__main__":
    # Change this to your session ID
    SESSION_ID = "session_new_test_002"
    
    interactive_query(SESSION_ID)