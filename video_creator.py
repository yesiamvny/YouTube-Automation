"""
video_creator.py - Video Assembly Engine
Uses MoviePy (FFmpeg) to stitch scene images with audio narration.
Supports Ken Burns effect (zoom/pan) and optional background music.
"""

import os
import random
from pathlib import Path
from datetime import datetime

from config import Config
from logger import Logger


class VideoCreator:
    """Assembles final video from scene images, audio, and optional background music."""

    def __init__(self, config: Config):
        """
        Initialize the VideoCreator.
        
        Args:
            config: Config object with video settings.
        """
        self.config = config
        self.logger = Logger.get_logger("VideoCreator")
        self.output_dir = config.videos_dir
        self.temp_dir = config.temp_dir
        self.music_dir = config.music_dir

        # Video settings
        video_cfg = config.video
        self.width = video_cfg.get("width", 1920)
        self.height = video_cfg.get("height", 1080)
        self.fps = video_cfg.get("fps", 24)
        self.codec = video_cfg.get("codec", "libx264")
        self.bitrate = video_cfg.get("bitrate", "5000k")
        self.bg_music_vol = video_cfg.get("background_music_volume", 0.08)
        self.ken_burns_zoom = video_cfg.get("ken_burns_zoom", 1.15)

    def create(self, script: dict, image_paths: list, audio_data: dict) -> str:
        """
        Create the final video from images and audio.
        
        Args:
            script: Script dictionary with scene information.
            image_paths: List of image file paths (one per scene).
            audio_data: Dictionary with 'scene_audios' and 'full_audio' paths.
        
        Returns:
            Path to the final output video file.
        """
        self.logger.info("Starting video creation for: '%s'", script.get("title", ""))

        try:
            import PIL.Image
            if not hasattr(PIL.Image, 'ANTIALIAS'):
                PIL.Image.ANTIALIAS = getattr(PIL.Image, 'Resampling', PIL.Image).LANCZOS

            from moviepy.editor import (
                ImageClip, AudioFileClip, CompositeVideoClip,
                concatenate_videoclips, CompositeAudioClip,
            )
        except ImportError:
            self.logger.error("moviepy is not installed properly. Run: pip install moviepy imageio imageio-ffmpeg")
            raise

        scene_audios = audio_data.get("scene_audios", [])
        scenes = script.get("scenes", [])

        # Build video clips from images + corresponding audio
        video_clips = []

        # Handle intro audio (first in scene_audios list)
        audio_index = 0

        # If there's an intro segment, create a clip for it using the first image
        if audio_index < len(scene_audios) and scene_audios[audio_index]:
            intro_audio_path = scene_audios[audio_index]
            if os.path.exists(intro_audio_path) and os.path.getsize(intro_audio_path) > 0:
                try:
                    intro_audio = AudioFileClip(intro_audio_path)
                    first_image = image_paths[0] if image_paths else None
                    if first_image and os.path.exists(first_image):
                        clip = self._create_scene_clip(
                            first_image, intro_audio.duration, ImageClip
                        )
                        clip = clip.set_audio(intro_audio)
                        video_clips.append(clip)
                except Exception as e:
                    self.logger.warning("Could not process intro audio: %s", e)
            audio_index += 1

        # Create clips for each scene
        for i, scene in enumerate(scenes):
            img_path = image_paths[i] if i < len(image_paths) else None
            audio_path = scene_audios[audio_index] if audio_index < len(scene_audios) else None
            audio_index += 1

            if not img_path or not os.path.exists(img_path):
                self.logger.warning("Missing image for scene %d, skipping.", i + 1)
                continue

            if not audio_path or not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
                # If no audio, show image for a default duration
                duration = 5.0
                clip = self._create_scene_clip(img_path, duration, ImageClip)
                video_clips.append(clip)
                continue

            try:
                audio_clip = AudioFileClip(audio_path)
                duration = audio_clip.duration

                clip = self._create_scene_clip(img_path, duration, ImageClip)
                clip = clip.set_audio(audio_clip)
                video_clips.append(clip)

            except Exception as e:
                self.logger.error("Error creating clip for scene %d: %s", i + 1, e)
                # Fallback: image-only clip for 5 seconds
                clip = self._create_scene_clip(img_path, 5.0, ImageClip)
                video_clips.append(clip)

        # Handle outro audio
        if audio_index < len(scene_audios) and scene_audios[audio_index]:
            outro_audio_path = scene_audios[audio_index]
            if os.path.exists(outro_audio_path) and os.path.getsize(outro_audio_path) > 0:
                try:
                    outro_audio = AudioFileClip(outro_audio_path)
                    last_image = image_paths[-1] if image_paths else None
                    if last_image and os.path.exists(last_image):
                        clip = self._create_scene_clip(
                            last_image, outro_audio.duration, ImageClip
                        )
                        clip = clip.set_audio(outro_audio)
                        video_clips.append(clip)
                except Exception as e:
                    self.logger.warning("Could not process outro audio: %s", e)

        if not video_clips:
            self.logger.error("No video clips were created. Aborting.")
            raise ValueError("No valid video clips could be created from the provided assets.")

        # Concatenate all scene clips
        self.logger.info("Concatenating %d video clips...", len(video_clips))
        final_video = concatenate_videoclips(video_clips, method="compose")

        # Add background music if available
        final_video = self._add_background_music(final_video, CompositeAudioClip)

        # Export final video
        title = script.get("title", "output")
        output_path = self._export_video(final_video, title)

        # Cleanup
        final_video.close()
        for clip in video_clips:
            clip.close()

        self.logger.info("Video creation complete: %s", output_path)
        return str(output_path)

    def _create_scene_clip(self, image_path: str, duration: float, ImageClip) -> object:
        """
        Create an image clip with Ken Burns effect (slow zoom).
        
        Args:
            image_path: Path to the scene image.
            duration: Duration in seconds.
            ImageClip: MoviePy ImageClip class.
        
        Returns:
            A MoviePy clip with zoom animation applied.
        """
        clip = ImageClip(image_path).set_duration(duration)

        # Resize to video dimensions
        clip = clip.resize((self.width, self.height))

        # Apply Ken Burns zoom effect
        zoom = self.ken_burns_zoom

        def zoom_effect(get_frame, t):
            """Apply a gradual zoom-in effect over the clip duration."""
            import numpy as np
            from PIL import Image as PILImage

            frame = get_frame(t)
            h, w = frame.shape[:2]

            # Calculate zoom factor based on time
            progress = t / max(duration, 0.1)
            current_zoom = 1.0 + (zoom - 1.0) * progress

            # Calculate crop dimensions
            new_w = int(w / current_zoom)
            new_h = int(h / current_zoom)
            x_offset = (w - new_w) // 2
            y_offset = (h - new_h) // 2

            # Crop and resize
            cropped = frame[y_offset:y_offset + new_h, x_offset:x_offset + new_w]
            img = PILImage.fromarray(cropped)
            img = img.resize((w, h), PILImage.LANCZOS)

            return np.array(img)

        clip = clip.fl(zoom_effect)
        return clip

    def _add_background_music(self, video_clip, CompositeAudioClip):
        """Add background music from the music/ directory if available."""
        music_files = list(self.music_dir.glob("*.mp3")) + list(self.music_dir.glob("*.wav"))

        if not music_files:
            self.logger.info("No background music found in %s.", self.music_dir)
            return video_clip

        # Pick a random music file
        music_file = random.choice(music_files)
        self.logger.info("Adding background music: %s", music_file.name)

        try:
            from moviepy.editor import AudioFileClip

            music = AudioFileClip(str(music_file))

            # Loop music if shorter than video
            video_duration = video_clip.duration
            if music.duration < video_duration:
                loops = int(video_duration / music.duration) + 1
                from moviepy.editor import concatenate_audioclips
                music = concatenate_audioclips([music] * loops)

            # Trim to video length and reduce volume
            music = music.subclip(0, video_duration)
            music = music.volumex(self.bg_music_vol)

            # Mix with existing audio
            if video_clip.audio is not None:
                mixed_audio = CompositeAudioClip([video_clip.audio, music])
            else:
                mixed_audio = music

            video_clip = video_clip.set_audio(mixed_audio)

        except Exception as e:
            self.logger.warning("Could not add background music: %s", e)

        return video_clip

    def _export_video(self, video_clip, title: str) -> Path:
        """Export the video clip to an MP4 file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in title)[:50]
        filename = f"video_{safe_title}_{timestamp}.mp4"
        output_path = self.output_dir / filename

        self.logger.info("Exporting video to: %s", output_path)

        video_clip.write_videofile(
            str(output_path),
            fps=self.fps,
            codec=self.codec,
            bitrate=self.bitrate,
            audio_codec="aac",
            preset="medium",
            threads=4,
            logger=None,  # Suppress moviepy's verbose output
        )

        file_size = os.path.getsize(output_path) / (1024 * 1024)
        self.logger.info("Video exported. Size: %.2f MB", file_size)

        return output_path
