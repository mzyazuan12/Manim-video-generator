#!/usr/bin/env python3
"""
Media Processor for TutorGPT

Centralized media processing including audio generation,
video merging, caption generation, and file management.
"""

import os
import re
import subprocess
import tempfile
import shutil
import logging
import json
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import time

from config import get_config
from cache_manager import get_cache_manager, CacheType, generate_content_hash
from llm_service import get_llm_service

logger = logging.getLogger(__name__)

class MediaError(Exception):
    """Base exception for media processing errors"""
    pass

class AudioGenerationError(MediaError):
    """Audio generation error"""
    pass

class VideoMergeError(MediaError):
    """Video merging error"""
    pass

class CaptionError(MediaError):
    """Caption processing error"""
    pass

class AudioFormat(Enum):
    """Supported audio formats"""
    MP3 = "mp3"
    WAV = "wav"
    AAC = "aac"

class VideoFormat(Enum):
    """Supported video formats"""
    MP4 = "mp4"
    AVI = "avi"
    MOV = "mov"

@dataclass
class AudioResult:
    """Result of audio generation"""
    success: bool
    audio_path: Optional[str] = None
    error_message: Optional[str] = None
    duration: float = 0.0
    generation_time: float = 0.0
    provider: Optional[str] = None
    voice_id: Optional[str] = None

@dataclass
class VideoMergeResult:
    """Result of video merging"""
    success: bool
    output_path: Optional[str] = None
    error_message: Optional[str] = None
    processing_time: float = 0.0
    final_duration: float = 0.0

@dataclass
class CaptionResult:
    """Result of caption generation"""
    success: bool
    captions: Optional[List[Dict[str, Any]]] = None
    srt_content: Optional[str] = None
    error_message: Optional[str] = None
    processing_time: float = 0.0

class AudioGenerator:
    """Handles audio generation from text"""
    
    def __init__(self):
        self.config = get_config()
        self.cache_manager = get_cache_manager()
        self.llm_service = get_llm_service()
    
    def generate_audio(self, text: str, language: str = "en", 
                      voice_id: Optional[str] = None, use_cache: bool = True) -> AudioResult:
        """Generate audio from text using TTS"""
        start_time = time.time()
        
        # Generate cache key
        cache_key = f"{text}_{language}_{voice_id or 'default'}"
        text_hash = generate_content_hash(cache_key)
        
        # Check cache first
        if use_cache:
            cached_audio = self.cache_manager.get_audio(text_hash)
            if cached_audio and os.path.exists(cached_audio):
                logger.info(f"Using cached audio: {cached_audio}")
                duration = self._get_audio_duration(cached_audio)
                return AudioResult(
                    success=True,
                    audio_path=cached_audio,
                    duration=duration,
                    generation_time=time.time() - start_time
                )
        
        try:
            # Clean and prepare text
            cleaned_text = self._clean_text_for_tts(text)
            
            if not cleaned_text.strip():
                return AudioResult(
                    success=False,
                    error_message="No valid text content for audio generation",
                    generation_time=time.time() - start_time
                )
            
            # Generate audio using LLM service
            audio_result = self.llm_service.generate_voice(
                text=cleaned_text,
                language=language,
                voice_id=voice_id
            )
            
            if not audio_result.success:
                return AudioResult(
                    success=False,
                    error_message=f"TTS generation failed: {audio_result.error_message}",
                    generation_time=time.time() - start_time
                )
            
            # Save audio to temporary file
            audio_path = self._save_audio_file(audio_result.audio_data, text_hash)
            
            if not audio_path:
                return AudioResult(
                    success=False,
                    error_message="Failed to save generated audio",
                    generation_time=time.time() - start_time
                )
            
            # Get audio duration
            duration = self._get_audio_duration(audio_path)
            
            # Cache the result
            if use_cache:
                self.cache_manager.cache_audio(text_hash, audio_path)
            
            return AudioResult(
                success=True,
                audio_path=audio_path,
                duration=duration,
                generation_time=time.time() - start_time,
                provider=audio_result.provider,
                voice_id=voice_id
            )
            
        except Exception as e:
            logger.error(f"Audio generation error: {str(e)}")
            return AudioResult(
                success=False,
                error_message=f"Audio generation failed: {str(e)}",
                generation_time=time.time() - start_time
            )
    
    def _clean_text_for_tts(self, text: str) -> str:
        """Clean text for TTS processing"""
        # Remove markdown formatting
        cleaned = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # Bold
        cleaned = re.sub(r'\*([^*]+)\*', r'\1', cleaned)    # Italic
        cleaned = re.sub(r'`([^`]+)`', r'\1', cleaned)      # Code
        
        # Remove URLs
        cleaned = re.sub(r'https?://\S+', '', cleaned)
        
        # Remove excessive whitespace
        cleaned = re.sub(r'\s+', ' ', cleaned)
        
        # Remove special characters that might cause TTS issues
        cleaned = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', cleaned)
        
        # Normalize punctuation for better speech
        cleaned = cleaned.replace('...', '. ')
        cleaned = cleaned.replace('--', ', ')
        
        return cleaned.strip()
    
    def _save_audio_file(self, audio_data: bytes, file_hash: str) -> Optional[str]:
        """Save audio data to file"""
        try:
            # Create audio directory if it doesn't exist
            audio_dir = os.path.join(self.config.media.output_dir, "audio")
            os.makedirs(audio_dir, exist_ok=True)
            
            # Generate filename
            filename = f"audio_{file_hash}.mp3"
            audio_path = os.path.join(audio_dir, filename)
            
            # Write audio data
            with open(audio_path, 'wb') as f:
                f.write(audio_data)
            
            logger.info(f"Audio saved to: {audio_path}")
            return audio_path
            
        except Exception as e:
            logger.error(f"Failed to save audio file: {str(e)}")
            return None
    
    def _get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration using ffprobe"""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', audio_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                duration = float(data.get('format', {}).get('duration', 0))
                return duration
            else:
                logger.warning(f"Failed to get audio duration: {result.stderr}")
                return 0.0
                
        except Exception as e:
            logger.warning(f"Error getting audio duration: {str(e)}")
            return 0.0

class VideoMerger:
    """Handles video and audio merging"""
    
    def __init__(self):
        self.config = get_config()
        self.cache_manager = get_cache_manager()
    
    def merge_video_audio(self, video_path: str, audio_path: str, 
                         output_path: Optional[str] = None, use_cache: bool = True) -> VideoMergeResult:
        """Merge video and audio files"""
        start_time = time.time()
        
        # Validate input files
        if not os.path.exists(video_path):
            return VideoMergeResult(
                success=False,
                error_message=f"Video file not found: {video_path}",
                processing_time=time.time() - start_time
            )
        
        if not os.path.exists(audio_path):
            return VideoMergeResult(
                success=False,
                error_message=f"Audio file not found: {audio_path}",
                processing_time=time.time() - start_time
            )
        
        # Generate cache key
        video_hash = generate_content_hash(f"{video_path}_{audio_path}")
        
        # Check cache first
        if use_cache:
            cached_video = self.cache_manager.get_video(video_hash)
            if cached_video and os.path.exists(cached_video):
                logger.info(f"Using cached merged video: {cached_video}")
                duration = self._get_video_duration(cached_video)
                return VideoMergeResult(
                    success=True,
                    output_path=cached_video,
                    processing_time=time.time() - start_time,
                    final_duration=duration
                )
        
        # Generate output path if not provided
        if output_path is None:
            output_dir = os.path.join(self.config.media.output_dir, "videos")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, f"merged_{video_hash}.mp4")
        
        try:
            # Use ffmpeg to merge video and audio
            result = self._execute_ffmpeg_merge(video_path, audio_path, output_path)
            
            if result.success:
                # Get final video duration
                duration = self._get_video_duration(output_path)
                result.final_duration = duration
                
                # Cache the result
                if use_cache:
                    self.cache_manager.cache_video(video_hash, output_path)
            
            result.processing_time = time.time() - start_time
            return result
            
        except Exception as e:
            logger.error(f"Video merge error: {str(e)}")
            return VideoMergeResult(
                success=False,
                error_message=f"Video merge failed: {str(e)}",
                processing_time=time.time() - start_time
            )
    
    def _execute_ffmpeg_merge(self, video_path: str, audio_path: str, output_path: str) -> VideoMergeResult:
        """Execute ffmpeg command to merge video and audio"""
        # Build ffmpeg command
        cmd = [
            'ffmpeg', '-y',  # Overwrite output file
            '-i', video_path,  # Input video
            '-i', audio_path,  # Input audio
            '-c:v', 'copy',    # Copy video codec
            '-c:a', 'aac',     # Use AAC audio codec
            '-strict', 'experimental',
            '-shortest',       # Use shortest stream duration
            output_path
        ]
        
        logger.info(f"Executing ffmpeg: {' '.join(cmd)}")
        
        try:
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config.performance.ffmpeg_timeout
            )
            
            if process.returncode == 0:
                if os.path.exists(output_path):
                    logger.info(f"Video merge successful: {output_path}")
                    return VideoMergeResult(
                        success=True,
                        output_path=output_path
                    )
                else:
                    return VideoMergeResult(
                        success=False,
                        error_message="Output file not created despite successful command"
                    )
            else:
                error_msg = process.stderr or "Unknown ffmpeg error"
                logger.error(f"ffmpeg failed: {error_msg}")
                return VideoMergeResult(
                    success=False,
                    error_message=f"ffmpeg error: {error_msg}"
                )
                
        except subprocess.TimeoutExpired:
            return VideoMergeResult(
                success=False,
                error_message=f"ffmpeg timed out after {self.config.performance.ffmpeg_timeout} seconds"
            )
        except Exception as e:
            return VideoMergeResult(
                success=False,
                error_message=f"ffmpeg execution failed: {str(e)}"
            )
    
    def _get_video_duration(self, video_path: str) -> float:
        """Get video duration using ffprobe"""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', video_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                duration = float(data.get('format', {}).get('duration', 0))
                return duration
            else:
                logger.warning(f"Failed to get video duration: {result.stderr}")
                return 0.0
                
        except Exception as e:
            logger.warning(f"Error getting video duration: {str(e)}")
            return 0.0

class CaptionGenerator:
    """Handles caption and SRT generation"""
    
    def __init__(self):
        self.config = get_config()
        self.cache_manager = get_cache_manager()
        self.llm_service = get_llm_service()
    
    def generate_captions(self, script: str, video_duration: float = 0.0, 
                         use_cache: bool = True) -> CaptionResult:
        """Generate captions from script"""
        start_time = time.time()
        
        # Generate cache key
        cache_key = f"{script}_{video_duration}"
        script_hash = generate_content_hash(cache_key)
        
        # Check cache first
        if use_cache:
            cached_captions = self.cache_manager.get_captions(script_hash)
            if cached_captions:
                logger.info("Using cached captions")
                srt_content = self._generate_srt_from_captions(cached_captions)
                return CaptionResult(
                    success=True,
                    captions=cached_captions,
                    srt_content=srt_content,
                    processing_time=time.time() - start_time
                )
        
        try:
            # Generate captions using LLM
            captions = self._generate_captions_with_llm(script, video_duration)
            
            if not captions:
                return CaptionResult(
                    success=False,
                    error_message="Failed to generate captions",
                    processing_time=time.time() - start_time
                )
            
            # Generate SRT content
            srt_content = self._generate_srt_from_captions(captions)
            
            # Cache the result
            if use_cache:
                self.cache_manager.cache_captions(script_hash, captions)
            
            return CaptionResult(
                success=True,
                captions=captions,
                srt_content=srt_content,
                processing_time=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"Caption generation error: {str(e)}")
            return CaptionResult(
                success=False,
                error_message=f"Caption generation failed: {str(e)}",
                processing_time=time.time() - start_time
            )
    
    def _generate_captions_with_llm(self, script: str, video_duration: float) -> Optional[List[Dict[str, Any]]]:
        """Generate captions using LLM"""
        try:
            # Prepare prompt for caption generation
            prompt = f"""
Generate captions for the following script. The video duration is {video_duration} seconds.
Create captions with appropriate timing, ensuring they are readable and well-paced.

Script:
{script}

Return the captions as a JSON array with the following format:
[
  {{
    "start": 0.0,
    "end": 3.0,
    "text": "Caption text here"
  }}
]

Ensure:
1. Captions are 1-3 seconds long for readability
2. Text is concise and clear
3. Timing covers the entire video duration
4. No overlapping time segments
"""
            
            # Use LLM to generate captions
            response = self.llm_service.make_request(
                prompt=prompt,
                max_tokens=2000,
                temperature=0.3
            )
            
            if not response.success:
                logger.error(f"LLM caption generation failed: {response.error_message}")
                return None
            
            # Parse JSON response
            try:
                captions = json.loads(response.content)
                
                # Validate caption format
                if self._validate_captions(captions):
                    return captions
                else:
                    logger.warning("Generated captions failed validation")
                    return self._fallback_captions(script, video_duration)
                    
            except json.JSONDecodeError:
                logger.warning("Failed to parse caption JSON, using fallback")
                return self._fallback_captions(script, video_duration)
            
        except Exception as e:
            logger.error(f"LLM caption generation error: {str(e)}")
            return self._fallback_captions(script, video_duration)
    
    def _validate_captions(self, captions: List[Dict[str, Any]]) -> bool:
        """Validate caption format and timing"""
        if not isinstance(captions, list):
            return False
        
        for caption in captions:
            if not isinstance(caption, dict):
                return False
            
            # Check required fields
            if not all(key in caption for key in ['start', 'end', 'text']):
                return False
            
            # Check data types
            if not isinstance(caption['start'], (int, float)):
                return False
            if not isinstance(caption['end'], (int, float)):
                return False
            if not isinstance(caption['text'], str):
                return False
            
            # Check timing logic
            if caption['start'] >= caption['end']:
                return False
            
            # Check text content
            if not caption['text'].strip():
                return False
        
        # Check for overlapping segments
        sorted_captions = sorted(captions, key=lambda x: x['start'])
        for i in range(len(sorted_captions) - 1):
            if sorted_captions[i]['end'] > sorted_captions[i + 1]['start']:
                return False
        
        return True
    
    def _fallback_captions(self, script: str, video_duration: float) -> List[Dict[str, Any]]:
        """Generate fallback captions by splitting script"""
        # Split script into sentences
        sentences = re.split(r'[.!?]+', script)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return [{
                "start": 0.0,
                "end": max(3.0, video_duration),
                "text": script[:100] + "..." if len(script) > 100 else script
            }]
        
        # Calculate timing
        duration_per_sentence = video_duration / len(sentences) if video_duration > 0 else 3.0
        duration_per_sentence = max(2.0, min(5.0, duration_per_sentence))  # Clamp between 2-5 seconds
        
        captions = []
        current_time = 0.0
        
        for sentence in sentences:
            end_time = current_time + duration_per_sentence
            
            captions.append({
                "start": current_time,
                "end": end_time,
                "text": sentence
            })
            
            current_time = end_time
        
        return captions
    
    def _generate_srt_from_captions(self, captions: List[Dict[str, Any]]) -> str:
        """Generate SRT content from captions"""
        srt_lines = []
        
        for i, caption in enumerate(captions, 1):
            # Format timestamps
            start_time = self._format_srt_timestamp(caption['start'])
            end_time = self._format_srt_timestamp(caption['end'])
            
            # Add SRT entry
            srt_lines.extend([
                str(i),
                f"{start_time} --> {end_time}",
                caption['text'],
                ""  # Empty line separator
            ])
        
        return "\n".join(srt_lines)
    
    def _format_srt_timestamp(self, seconds: float) -> str:
        """Format timestamp for SRT format (HH:MM:SS,mmm)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        milliseconds = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"
    
    def generate_srt_from_script(self, script: str, video_duration: float = 0.0) -> str:
        """Generate SRT content directly from script (convenience method)"""
        result = self.generate_captions(script, video_duration)
        
        if result.success and result.srt_content:
            return result.srt_content
        else:
            # Fallback SRT generation
            fallback_captions = self._fallback_captions(script, video_duration)
            return self._generate_srt_from_captions(fallback_captions)

class MediaProcessor:
    """Main media processor that coordinates all media operations"""
    
    def __init__(self):
        self.config = get_config()
        self.audio_generator = AudioGenerator()
        self.video_merger = VideoMerger()
        self.caption_generator = CaptionGenerator()
    
    def process_complete_media(self, video_path: str, script: str, 
                              language: str = "en", voice_id: Optional[str] = None) -> Dict[str, Any]:
        """Process complete media pipeline: audio generation, video merging, and captions"""
        results = {
            "success": False,
            "audio_result": None,
            "merge_result": None,
            "caption_result": None,
            "final_video_path": None,
            "srt_content": None,
            "error_message": None
        }
        
        try:
            # Step 1: Generate audio
            logger.info("Generating audio from script...")
            audio_result = self.audio_generator.generate_audio(script, language, voice_id)
            results["audio_result"] = audio_result
            
            if not audio_result.success:
                results["error_message"] = f"Audio generation failed: {audio_result.error_message}"
                return results
            
            # Step 2: Merge video and audio
            logger.info("Merging video and audio...")
            merge_result = self.video_merger.merge_video_audio(video_path, audio_result.audio_path)
            results["merge_result"] = merge_result
            
            if not merge_result.success:
                results["error_message"] = f"Video merge failed: {merge_result.error_message}"
                return results
            
            # Step 3: Generate captions
            logger.info("Generating captions...")
            caption_result = self.caption_generator.generate_captions(
                script, merge_result.final_duration
            )
            results["caption_result"] = caption_result
            
            if not caption_result.success:
                logger.warning(f"Caption generation failed: {caption_result.error_message}")
                # Continue without captions
            
            # Success
            results["success"] = True
            results["final_video_path"] = merge_result.output_path
            results["srt_content"] = caption_result.srt_content if caption_result.success else None
            
            logger.info("Media processing completed successfully")
            return results
            
        except Exception as e:
            logger.error(f"Media processing error: {str(e)}")
            results["error_message"] = f"Media processing failed: {str(e)}"
            return results
    
    def cleanup_temp_files(self, *file_paths: str):
        """Clean up temporary files"""
        for file_path in file_paths:
            try:
                if file_path and os.path.exists(file_path):
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        logger.info(f"Cleaned up file: {file_path}")
                    elif os.path.isdir(file_path) and file_path.startswith('/tmp'):
                        shutil.rmtree(file_path)
                        logger.info(f"Cleaned up directory: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to cleanup {file_path}: {str(e)}")

# Global media processor instance
_media_processor_instance = None

def get_media_processor() -> MediaProcessor:
    """Get global media processor instance (singleton pattern)"""
    global _media_processor_instance
    if _media_processor_instance is None:
        _media_processor_instance = MediaProcessor()
    return _media_processor_instance

def reload_media_processor() -> MediaProcessor:
    """Reload media processor (useful for testing)"""
    global _media_processor_instance
    _media_processor_instance = None
    return get_media_processor()

# Utility functions
def generate_audio_from_text(text: str, language: str = "en", voice_id: Optional[str] = None) -> AudioResult:
    """Generate audio from text (convenience function)"""
    processor = get_media_processor()
    return processor.audio_generator.generate_audio(text, language, voice_id)

def merge_video_and_audio(video_path: str, audio_path: str, output_path: Optional[str] = None) -> VideoMergeResult:
    """Merge video and audio (convenience function)"""
    processor = get_media_processor()
    return processor.video_merger.merge_video_audio(video_path, audio_path, output_path)

def generate_captions_from_script(script: str, video_duration: float = 0.0) -> CaptionResult:
    """Generate captions from script (convenience function)"""
    processor = get_media_processor()
    return processor.caption_generator.generate_captions(script, video_duration)

def generate_srt_from_script(script: str, video_duration: float = 0.0) -> str:
    """Generate SRT from script (convenience function)"""
    processor = get_media_processor()
    return processor.caption_generator.generate_srt_from_script(script, video_duration)

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test audio generation
    test_script = "Hello, this is a test script for audio generation. It should be converted to speech."
    
    audio_result = generate_audio_from_text(test_script)
    print(f"Audio generation: {'✓' if audio_result.success else '✗'}")
    if audio_result.success:
        print(f"Audio path: {audio_result.audio_path}")
        print(f"Duration: {audio_result.duration:.2f}s")
    else:
        print(f"Error: {audio_result.error_message}")
    
    # Test caption generation
    caption_result = generate_captions_from_script(test_script, 10.0)
    print(f"Caption generation: {'✓' if caption_result.success else '✗'}")
    if caption_result.success:
        print(f"Generated {len(caption_result.captions)} captions")
        print("SRT preview:")
        print(caption_result.srt_content[:200] + "..." if len(caption_result.srt_content) > 200 else caption_result.srt_content)
    else:
        print(f"Error: {caption_result.error_message}")
    
    print("Media processor initialized successfully")