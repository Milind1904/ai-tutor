import { useRef, useEffect } from "react";
import { getVideoStreamUrl } from "../api/courseApi";
import { useAuthStore } from "../store/authStore";

interface VideoPlayerProps {
  videoS3Key: string;
  onTimeUpdate: (seconds: number) => void;
}

/**
 * VideoPlayer — native HTML5 video with HTTP 206 streaming.
 *
 * The JWT token is appended as a query param because the browser's
 * <video> element cannot set custom Authorization headers.
 * This mirrors the WebSocket auth pattern used in chatSocket.ts.
 */
export default function VideoPlayer({ videoS3Key, onTimeUpdate }: VideoPlayerProps) {
  const { user } = useAuthStore();
  const videoRef = useRef<HTMLVideoElement>(null);

  const videoUrl = `${getVideoStreamUrl(videoS3Key)}?token=${user?.token ?? ""}`;

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    function handleTimeUpdate() {
      if (video) onTimeUpdate(Math.floor(video.currentTime));
    }

    video.addEventListener("timeupdate", handleTimeUpdate);
    return () => video.removeEventListener("timeupdate", handleTimeUpdate);
  }, [onTimeUpdate]);

  return (
    <div className="w-full h-full bg-black flex items-center justify-center">
      <video
        ref={videoRef}
        src={videoUrl}
        controls
        className="w-full h-full object-contain"
      />
    </div>
  );
}
