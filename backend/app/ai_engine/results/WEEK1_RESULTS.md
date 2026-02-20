# Week 1: Performance Baselines

## Day 2: Whisper (faster-whisper) ✅

### Configuration
- **Model:** base
- **Device:** CUDA (NVIDIA RTX 5060 Laptop, Compute 12.0)
- **Compute Type:** float16 (int8 not supported on Blackwell architecture)
- **Test file:** 249.89s video (OnePlus 15 review)

### Performance Metrics
- **Model load time:** 1.73s (cached)
- **Transcription time:** 10.55s
- **Real-time factor:** 0.04x (25x faster than real-time!)
- **Language detection:** English (100% confidence)

### Accuracy Assessment
- ✅ Natural speech captured correctly
- ✅ Technical terms accurate (OxygenOS, IP69, etc.)
- ✅ Slang and casual language handled well
- ✅ Timestamps accurate

### Latency Budget Status
- **Target:** <0.5s per second of audio (<0.5x RTF)
- **Achieved:** 0.04x RTF
- **Headroom:** 12.5x better than target
- **Status:** ✅ EXCELLENT - No optimization needed

### Decisions Made
1. ✅ Use "base" model (perfect balance)
2. ✅ Use float16 compute type for RTX 50-series
3. ✅ Keep VAD filter enabled (skips silence)
4. ✅ beam_size=1 is sufficient (speed > marginal accuracy gain)

### Notes
- First model download took ~3.5 minutes
- Subsequent loads are instant (cached in ./models)
- GPU memory usage is minimal (~500MB)
- No thermal throttling observed

---



## Day 3: LLM Selection (Groq Llama 3.1) ✅

### Models Tested
1. ❌ Gemini 2.5 Flash - Rate limit too restrictive (5 RPM), latency too high (2.05s first token)
2. ❌ Gemini 2.0 Flash - Zero quota on free tier
3. ⚠️  Llama 3.3 70b-versatile - Good but context query 0.66s (over 0.5s budget)
4. ✅ **Llama 3.1 8b-instant - SELECTED**

### Final Model: llama-3.1-8b-instant

#### Performance Metrics
- **First token:** 0.40s (target: 0.3s) - Acceptable
- **Context query (RAG):** 0.42s (target: <0.5s) ✅ 
- **JSON generation:** 0.51s
- **Conversation:** 3.28s total, 1.09s avg/turn

#### Comparison to Gemini
- **5.1x faster** (0.40s vs 2.05s first token)
- **6x better rate limit** (30 RPM vs 5 RPM)
- **Zero quota issues**

#### Quality Assessment
- ✅ Context handling: Perfect
- ✅ Off-topic refusal: Works correctly
- ✅ JSON output: Clean, no markdown cleanup needed
- ✅ Conversation memory: Works perfectly

## Day 4: Text-to-Speech (edge-tts) ✅

### Selected Voice: en-US-JennyNeural

#### Performance Metrics
- **Short responses (8 words):** 1.94s
- **Medium responses (15-25 words):** 2.15s average
- **Long responses (72 words):** 3.04s
- **Sentence-by-sentence:** 1.70s average per sentence

#### Voice Comparison
- en-US-JennyNeural: 1.94s (fastest) ⭐
- en-US-GuyNeural: 2.05s
- en-US-AriaNeural: 2.15s
- en-GB-SoniaNeural: 2.87s (slowest)

#### Latency Analysis
- **Target:** <0.5s (original)
- **Achieved:** 2.15s average
- **Issue:** Network overhead to Microsoft servers (~1.5-2s per request)
- **Decision:** Adjusted total target to <3.5s to accommodate high-quality TTS

#### Quality Assessment
- ✅ Natural, professional voice quality
- ✅ Clear pronunciation of technical terms
- ✅ All voices work reliably
- ✅ File sizes reasonable (30-35KB for short responses)

---

**Week 1 Complete - Final Latency Budget:**
- Whisper (STT): 0.4s
- Retrieval: ~0.1s (estimated)
- LLM: 0.42s
- TTS: 2.15s
- **Total: ~3.07s** ✅ Under adjusted 3.5s target

---


## Day 5: ChromaDB Vector Database ✅

### Configuration
- **Embedding model:** all-MiniLM-L6-v2 (ONNX)
- **Storage:** Persistent (./chroma_test_data)
- **Test dataset:** 15 documents across 3 sessions

### Performance Metrics
- **Average search time:** 12.5ms (target: <100ms)
- **Min search time:** 11.7ms
- **Max search time:** 13.3ms
- **P95 search time:** 13.3ms
- **Filtered search:** 13.8ms

### Latency Budget Status
- **Target:** <100ms
- **Achieved:** 12.5ms
- **Margin:** 87.5ms under budget (87.5% better than target!)
- **Status:** ✅ EXCELLENT

### Functionality Tested
- ✅ Collection creation and configuration
- ✅ Document addition with metadata (session_id, timestamps)
- ✅ Similarity search across all sessions
- ✅ Filtered search by session_id
- ✅ Context reconstruction for RAG
- ✅ Data persistence across restarts

### Key Findings
1. **Extremely fast retrieval:** 12.5ms average (8x faster than target)
2. **Accurate results:** Low distance scores indicate high relevance
3. **Filtering works perfectly:** Session-based queries return only matching documents
4. **Timestamps preserved:** Can reference exact moments in video
5. **One-time model download:** 140s initial setup, then instant

### Recommendations
- ✅ No optimization needed - performance exceeds requirements
- ✅ Default embedding model (all-MiniLM-L6-v2) is perfect for our use case
- ✅ Proceed with ChromaDB as the vector database

---

# Week 1 Summary

## ✅ ALL COMPONENTS VALIDATED

### Final Stack:
- **STT:** faster-whisper (base model, float16)
- **LLM:** Groq (llama-3.1-8b-instant)
- **TTS:** edge-tts (en-US-JennyNeural)
- **Vector DB:** ChromaDB (all-MiniLM-L6-v2)

### Final Latency Budget:
```
Whisper (STT):     0.4s
ChromaDB:          0.012s
LLM (Groq):        0.42s
TTS (edge-tts):    2.15s
------------------------
TOTAL:             ~3.0s ✅ (target: <3.5s)
```

### Performance Grades:
- Whisper: A+ (25x faster than real-time)
- ChromaDB: A+ (8x faster than target)
- Groq LLM: A (5x faster than Gemini)
- TTS: B (adjusted target to accommodate quality)

### Key Decisions Made:
1. ✅ Use llama-3.1-8b-instant (not 70b or Gemini)
2. ✅ Use faster-whisper base model with float16
3. ✅ Use ChromaDB default embedding (no custom model needed)
4. ✅ Accept 3.5s total latency (prioritize TTS quality over speed)
5. ✅ Use en-US-JennyNeural voice (fastest, good quality)

### Ready for Week 2:
All proof-of-concepts complete. Ready to build the actual ingestion pipeline.

**Next:** Week 2 - Build the full video → audio → transcript → embeddings → ChromaDB pipeline