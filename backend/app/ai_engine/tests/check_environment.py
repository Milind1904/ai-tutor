"""
Environment verification script.
Run this before starting any Week 1 work.
Usage: python check_environment.py
"""

import sys
import time

results = []

def check(label, fn):
    try:
        start = time.time()
        fn()
        elapsed = round((time.time() - start) * 1000, 2)
        results.append((label, "✅ OK", f"{elapsed}ms"))
        print(f"✅  {label}")
    except Exception as e:
        results.append((label, "❌ FAILED", str(e)))
        print(f"❌  {label} → {e}")

# --- Core ---
def check_python():
    assert sys.version_info[:2] == (3, 11), f"Expected 3.11, got {sys.version_info[:2]}"

check("Python 3.11.x", check_python)
check("torch (PyTorch)",     lambda: __import__("torch"))
check("torch CUDA available",lambda: __import__("torch").cuda.is_available() or (_ for _ in ()).throw(RuntimeError("CUDA not available")))

# --- Backend ---
check("fastapi",             lambda: __import__("fastapi"))
check("sqlalchemy",          lambda: __import__("sqlalchemy"))

# --- AI / RAG ---
check("langchain",           lambda: __import__("langchain"))
check("chromadb",            lambda: __import__("chromadb"))
check("google.generativeai", lambda: __import__("google.generativeai"))

# --- Audio / Video ---
check("faster_whisper",      lambda: __import__("faster_whisper"))
check("edge_tts",            lambda: __import__("edge_tts"))
check("av (PyAV)",           lambda: __import__("av"))
check("ffmpeg (python)",     lambda: __import__("ffmpeg"))

# --- Utilities ---
check("numpy",               lambda: __import__("numpy"))
check("pydantic",            lambda: __import__("pydantic"))

# --- Summary ---
print("\n" + "="*45)
print(f"{'Component':<25} {'Status':<12} {'Detail'}")
print("="*45)
for label, status, detail in results:
    print(f"{label:<25} {status:<12} {detail}")

failed = [r for r in results if "FAILED" in r[1]]
print("="*45)
if failed:
    print(f"\n⚠️  {len(failed)} component(s) failed. Fix before proceeding.")
else:
    print("\n🎉 All checks passed. Ready to start Week 1!")