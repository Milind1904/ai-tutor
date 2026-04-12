import { useRef } from "react";
import type { ChatSocket } from "../api/chatSocket";
import { useChatStore } from "../store/chatStore";

interface VoiceRecorderProps {
  socket: ChatSocket | null;
}

// ─────────────────────────────────────────────────────────
// WAV ENCODING
// ─────────────────────────────────────────────────────────

/**
 * Encode float32 PCM samples into a WAV ArrayBuffer.
 * Output: 16-bit PCM, mono, at the given sampleRate.
 */
function encodeWAV(samples: Float32Array, sampleRate: number): ArrayBuffer {
  const numChannels = 1;
  const bitsPerSample = 16;
  const byteRate = (sampleRate * numChannels * bitsPerSample) / 8;
  const blockAlign = (numChannels * bitsPerSample) / 8;
  const dataSize = samples.length * 2; // 2 bytes per 16-bit sample
  const buffer = new ArrayBuffer(44 + dataSize);
  const view = new DataView(buffer);

  function writeStr(offset: number, str: string) {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  }

  // RIFF chunk
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataSize, true);
  writeStr(8, "WAVE");

  // fmt sub-chunk
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);           // Subchunk1Size (PCM = 16)
  view.setUint16(20, 1, true);            // AudioFormat   (PCM = 1)
  view.setUint16(22, numChannels, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, byteRate, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, bitsPerSample, true);

  // data sub-chunk
  writeStr(36, "data");
  view.setUint32(40, dataSize, true);

  // PCM samples: float32 clamped → int16
  let offset = 44;
  for (let i = 0; i < samples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, clamped * 0x7fff, true);
    offset += 2;
  }

  return buffer;
}

/**
 * Resample a Blob of browser-captured audio to 16kHz mono WAV.
 * faster-whisper requires exactly 16kHz mono input.
 *
 * Pipeline:
 *   Blob → ArrayBuffer → AudioContext.decodeAudioData
 *        → OfflineAudioContext (1ch, 16kHz) → startRendering
 *        → Float32Array → encodeWAV → Blob
 */
async function resampleTo16kMono(audioBlob: Blob): Promise<Blob> {
  const TARGET_SAMPLE_RATE = 16000;
  const arrayBuffer = await audioBlob.arrayBuffer();

  const audioCtx = new AudioContext();
  const inputBuffer = await audioCtx.decodeAudioData(arrayBuffer);
  await audioCtx.close();

  // Take channel 0 (mix down to mono if stereo)
  const monoData = inputBuffer.getChannelData(0);
  const outputLength = Math.ceil(
    (monoData.length * TARGET_SAMPLE_RATE) / inputBuffer.sampleRate
  );

  const offlineCtx = new OfflineAudioContext(1, outputLength, TARGET_SAMPLE_RATE);
  const monoBuffer = offlineCtx.createBuffer(1, monoData.length, inputBuffer.sampleRate);
  monoBuffer.copyToChannel(monoData, 0);

  const source = offlineCtx.createBufferSource();
  source.buffer = monoBuffer;
  source.connect(offlineCtx.destination);
  source.start(0);

  const resampledBuffer = await offlineCtx.startRendering();
  const wavBuffer = encodeWAV(resampledBuffer.getChannelData(0), TARGET_SAMPLE_RATE);
  return new Blob([wavBuffer], { type: "audio/wav" });
}

// ─────────────────────────────────────────────────────────
// COMPONENT
// ─────────────────────────────────────────────────────────

/**
 * VoiceRecorder — push-to-hold mic button.
 *
 * On hold: captures mic audio via MediaRecorder.
 * On release: resamples to 16kHz mono WAV, creates user + AI
 * message placeholders in chatStore, then sends binary over WS.
 */
export default function VoiceRecorder({ socket }: VoiceRecorderProps) {
  const { isRecording, setIsRecording, addMessage } = useChatStore();
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);

  async function startRecording() {
    if (isRecording) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        // Release the mic track immediately
        streamRef.current?.getTracks().forEach((t) => t.stop());
        streamRef.current = null;

        const rawBlob = new Blob(chunksRef.current, { type: "audio/webm" });
        chunksRef.current = [];

        if (!socket?.isOpen()) return;

        try {
          const wavBlob = await resampleTo16kMono(rawBlob);

          addMessage({
            id: crypto.randomUUID(),
            role: "user",
            text: "🎤 Voice message",
            timestamp: new Date(),
          });
          addMessage({
            id: crypto.randomUUID(),
            role: "ai",
            text: "",
            timestamp: new Date(),
            isStreaming: true,
          });

          socket.sendAudio(wavBlob);
        } catch (err) {
          console.error("Audio processing failed:", err);
        }
      };

      recorder.start();
      setIsRecording(true);
    } catch {
      console.error("Microphone access denied or unavailable.");
    }
  }

  function stopRecording() {
    if (!isRecording) return;
    mediaRecorderRef.current?.stop();
    setIsRecording(false);
  }

  const isDisabled = !socket?.isOpen();

  return (
    <button
      onPointerDown={startRecording}
      onPointerUp={stopRecording}
      onPointerLeave={stopRecording}
      disabled={isDisabled}
      title={isDisabled ? "Waiting for connection…" : "Hold to talk"}
      className={`relative flex-shrink-0 w-10 h-10 rounded-xl flex items-center justify-center
        transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2
        focus:ring-offset-gray-900 disabled:opacity-40 disabled:cursor-not-allowed
        ${isRecording
          ? "bg-red-600 focus:ring-red-500"
          : "bg-gray-700 hover:bg-gray-600 focus:ring-indigo-500"
        }`}
    >
      {isRecording && (
        <span className="absolute inset-0 rounded-xl bg-red-500 animate-ping opacity-60" />
      )}
      {/* Mic icon */}
      <svg
        className="w-4 h-4 text-white relative z-10"
        fill="currentColor"
        viewBox="0 0 24 24"
      >
        <path d="M12 1a4 4 0 0 1 4 4v6a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4z" />
        <path d="M19 11a1 1 0 1 0-2 0 5 5 0 0 1-10 0 1 1 0 1 0-2 0 7 7 0 0 0 6 6.93V21H9a1 1 0 1 0 0 2h6a1 1 0 1 0 0-2h-2v-3.07A7 7 0 0 0 19 11z" />
      </svg>
    </button>
  );
}
