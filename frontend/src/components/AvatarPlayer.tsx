import { useEffect, useRef, useState, useCallback } from "react";

interface Props {
  audioChunks: string[];   // base64 audio chunks to queue and play
  onQueueEmpty?: () => void;
}

export default function AvatarPlayer({ audioChunks, onQueueEmpty }: Props) {
  const [isPlaying, setIsPlaying] = useState(false);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const queueRef = useRef<string[]>([]);
  const playingRef = useRef(false);
  const playNextRef = useRef<() => void>(() => {});

  const getCtx = useCallback(() => {
    if (!audioCtxRef.current) {
      audioCtxRef.current = new AudioContext();
    }
    return audioCtxRef.current;
  }, []);

  const playNext = useCallback(async () => {
    if (playingRef.current || queueRef.current.length === 0) {
      if (queueRef.current.length === 0) {
        setIsPlaying(false);
        onQueueEmpty?.();
      }
      return;
    }

    const b64 = queueRef.current.shift()!;
    playingRef.current = true;
    setIsPlaying(true);

    try {
      const ctx = getCtx();
      const binary = atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);

      const buffer = await ctx.decodeAudioData(bytes.buffer);
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);
      source.onended = () => {
        playingRef.current = false;
        playNextRef.current();
      };
      source.start();
    } catch {
      playingRef.current = false;
      playNextRef.current();
    }
  }, [getCtx, onQueueEmpty]);

  useEffect(() => {
    playNextRef.current = () => {
      void playNext();
    };
  }, [playNext]);

  useEffect(() => {
    if (audioChunks.length === 0) return;
    const last = audioChunks[audioChunks.length - 1];
    if (!queueRef.current.includes(last)) {
      queueRef.current.push(last);
      window.setTimeout(() => playNextRef.current(), 0);
    }
  }, [audioChunks]);

  useEffect(() => {
    return () => {
      audioCtxRef.current?.close();
    };
  }, []);

  return (
    <div className="flex flex-col items-center gap-4">
      {/* Avatar image */}
      <div className="w-32 h-32 rounded-full bg-indigo-900 border-2 border-indigo-500 flex items-center justify-center overflow-hidden">
        <svg className="w-20 h-20 text-indigo-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
            d="M12 14c3.314 0 6-2.686 6-6S15.314 2 12 2 6 4.686 6 8s2.686 6 6 6zm0 2c-4.418 0-8 2.015-8 4.5V22h16v-1.5c0-2.485-3.582-4.5-8-4.5z"
          />
        </svg>
      </div>

      {/* Waveform */}
      <div className="flex items-end gap-1 h-8">
        {[1, 0.4, 0.7, 0.3, 0.9, 0.5, 0.8, 0.2, 0.6, 1].map((scale, i) => (
          <div
            key={i}
            className="w-1.5 rounded-full bg-indigo-400"
            style={{
              height: isPlaying ? `${scale * 28 + 4}px` : "4px",
              transition: isPlaying
                ? `height ${0.3 + i * 0.04}s ease-in-out ${i * 0.05}s`
                : "height 0.2s ease-out",
              animationDelay: `${i * 60}ms`,
            }}
          />
        ))}
      </div>

      <span className="text-xs text-gray-500">
        {isPlaying ? "Speaking…" : "Listening"}
      </span>
    </div>
  );
}
