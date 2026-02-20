"""
Audio Loader - Extract audio from video files
Part of the ingestion pipeline: Video → Audio → Transcript → Embeddings

Usage:
    from ingestion.audio_loader import extract_audio
    audio_path = extract_audio("path/to/video.mp4", "output/audio.wav")
"""

import os
import av
import numpy as np
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def extract_audio(
    video_path: str,
    output_path: str = None,
    sample_rate: int = 16000,
    channels: int = 1
) -> str:
    """
    Extract audio from video file using PyAV.
    
    Args:
        video_path: Path to input video file (.mp4, .mkv, .avi, etc.)
        output_path: Path to save extracted audio (.wav). 
                     If None, saves to same directory as video with .wav extension.
        sample_rate: Audio sample rate in Hz (default: 16000 - Whisper's preferred rate)
        channels: Number of audio channels (default: 1 for mono)
    
    Returns:
        Path to the extracted audio file
    
    Raises:
        FileNotFoundError: If video file doesn't exist
        RuntimeError: If audio extraction fails
        ValueError: If video has no audio track
    
    Example:
        >>> audio_path = extract_audio("lecture.mp4", "lecture_audio.wav")
        >>> print(f"Audio saved to: {audio_path}")
    """
    
    # Validate input file exists
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    
    # Determine output path
    if output_path is None:
        base = os.path.splitext(video_path)[0]
        output_path = f"{base}.wav"
    
    # Ensure output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    logger.info(f"Extracting audio from: {video_path}")
    logger.info(f"Output: {output_path}")
    logger.info(f"Target format: {sample_rate}Hz, {channels} channel(s)")
    
    try:
        # Open video file
        container = av.open(video_path)
        
        # Check if video has audio
        audio_stream = None
        for stream in container.streams.audio:
            audio_stream = stream
            break
        
        if audio_stream is None:
            raise ValueError(f"No audio track found in video: {video_path}")
        
        logger.info(f"Found audio stream: {audio_stream.codec_context.name}, "
                   f"{audio_stream.rate}Hz, {audio_stream.channels} channels")
        
        # Collect audio frames
        audio_frames = []
        
        for frame in container.decode(audio=0):
            # Resample to target rate and convert to mono if needed
            resampler = av.AudioResampler(
                format='s16',
                layout='mono' if channels == 1 else 'stereo',
                rate=sample_rate
            )
            
            resampled_frames = resampler.resample(frame)
            
            for resampled_frame in resampled_frames:
                audio_frames.append(resampled_frame.to_ndarray())
        
        container.close()
        
        if not audio_frames:
            raise RuntimeError("No audio frames extracted from video")
        
        # Concatenate all frames
        audio_data = np.concatenate(audio_frames, axis=1)
        
        logger.info(f"Extracted {audio_data.shape[1]} audio samples")
        logger.info(f"Duration: {audio_data.shape[1] / sample_rate:.2f} seconds")
        
        # Write to WAV file
        output_container = av.open(output_path, 'w')
        output_stream = output_container.add_stream('pcm_s16le', rate=sample_rate)
        output_stream.layout = 'mono' if channels == 1 else 'stereo'
        
        # Create audio frame
        frame = av.AudioFrame.from_ndarray(
            audio_data,
            format='s16',
            layout='mono' if channels == 1 else 'stereo'
        )
        frame.rate = sample_rate
        
        for packet in output_stream.encode(frame):
            output_container.mux(packet)
        
        # Flush remaining packets
        for packet in output_stream.encode(None):
            output_container.mux(packet)
        
        output_container.close()
        
        # Verify output file was created
        if not os.path.exists(output_path):
            raise RuntimeError("Audio file was not created")
        
        file_size = os.path.getsize(output_path) / (1024 * 1024)  # MB
        logger.info(f"✅ Audio extraction complete: {output_path}")
        logger.info(f"File size: {file_size:.2f} MB")
        
        return output_path
    
    except av.AVError as e:
        raise RuntimeError(f"PyAV error during audio extraction: {e}")
    except Exception as e:
        raise RuntimeError(f"Unexpected error during audio extraction: {e}")


def validate_audio_file(audio_path: str) -> dict:
    """
    Validate and get info about an audio file.
    
    Args:
        audio_path: Path to audio file
    
    Returns:
        Dictionary with audio file metadata
    
    Example:
        >>> info = validate_audio_file("audio.wav")
        >>> print(f"Duration: {info['duration']}s")
    """
    
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    try:
        container = av.open(audio_path)
        audio_stream = container.streams.audio[0]
        
        info = {
            'path': audio_path,
            'codec': audio_stream.codec_context.name,
            'sample_rate': audio_stream.rate,
            'channels': audio_stream.channels,
            'duration': float(container.duration) / av.time_base if container.duration else None,
            'file_size_mb': os.path.getsize(audio_path) / (1024 * 1024)
        }
        
        container.close()
        
        return info
    
    except Exception as e:
        raise RuntimeError(f"Error validating audio file: {e}")


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test audio extraction with the sample video
    """
    import sys
    
    # Use the sample video from Week 1
    test_video = "sample_data/sample_video.mp4"
    test_output = "sample_data/extracted_audio.wav"
    
    print("="*60)
    print("AUDIO LOADER - STANDALONE TEST")
    print("="*60)
    
    if not os.path.exists(test_video):
        print(f"❌ Test video not found: {test_video}")
        print("Please ensure sample_data/sample_video.mp4 exists")
        sys.exit(1)
    
    try:
        # Extract audio
        audio_path = extract_audio(test_video, test_output)
        
        # Validate the extracted audio
        print("\n" + "="*60)
        print("VALIDATING EXTRACTED AUDIO")
        print("="*60)
        
        info = validate_audio_file(audio_path)
        
        print(f"\n📊 Audio File Info:")
        print(f"  Path: {info['path']}")
        print(f"  Codec: {info['codec']}")
        print(f"  Sample rate: {info['sample_rate']} Hz")
        print(f"  Channels: {info['channels']}")
        print(f"  Duration: {info['duration']:.2f} seconds")
        print(f"  File size: {info['file_size_mb']:.2f} MB")
        
        # Verify it matches Whisper's requirements
        print("\n🎯 Whisper Compatibility Check:")
        
        checks = {
            "Sample rate (16kHz)": info['sample_rate'] == 16000,
            "Mono audio": info['channels'] == 1,
            "File exists": os.path.exists(audio_path),
            "Non-zero duration": info['duration'] and info['duration'] > 0
        }
        
        all_passed = all(checks.values())
        
        for check, passed in checks.items():
            status = "✅" if passed else "❌"
            print(f"  {status} {check}")
        
        if all_passed:
            print("\n✅ Audio extraction successful!")
            print(f"Ready to use with Whisper: {audio_path}")
        else:
            print("\n⚠️  Some checks failed - review the audio file")
        
        print("\n" + "="*60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)