"""
config.py - Configuration Manager
Loads environment variables from .env and settings from config/config.json.
Provides a single Config object for all modules to access settings.
"""

import os
import json
from pathlib import Path
from dotenv import load_dotenv


class Config:
    """Central configuration manager for the YouTube Automation System."""

    def __init__(self, config_path: str = None):
        """
        Initialize configuration by loading .env and config.json.
        
        Args:
            config_path: Optional path to config.json. Defaults to config/config.json.
        """
        # Determine the project root directory
        self.root_dir = Path(__file__).parent.resolve()

        # Load environment variables from .env
        env_path = self.root_dir / ".env"
        load_dotenv(dotenv_path=env_path)

        # Load config.json
        if config_path is None:
            config_path = self.root_dir / "config" / "config.json"
        else:
            config_path = Path(config_path)

        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                self._config = json.load(f)
        else:
            print(f"[WARNING] Config file not found at {config_path}. Using defaults.")
            self._config = {}

        # Ensure all output directories exist
        self._ensure_directories()

    # -------------------------------------------------------------------------
    # API Keys (from .env)
    # -------------------------------------------------------------------------
    @property
    def gemini_api_key(self) -> str:
        return os.getenv("GEMINI_API_KEY", "")

    @property
    def openai_api_key(self) -> str:
        return os.getenv("OPENAI_API_KEY", "")

    @property
    def image_api_key(self) -> str:
        return os.getenv("IMAGE_API_KEY", "")

    @property
    def image_api_provider(self) -> str:
        return os.getenv("IMAGE_API_PROVIDER", "placeholder")

    @property
    def facebook_page_id(self) -> str:
        return os.getenv("FACEBOOK_PAGE_ID", "")

    @property
    def facebook_page_access_token(self) -> str:
        return os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN", "")

    # -------------------------------------------------------------------------
    # AI Provider
    # -------------------------------------------------------------------------
    @property
    def ai_provider(self) -> str:
        return self._config.get("ai_provider", "gemini")

    # -------------------------------------------------------------------------
    # Content Settings
    # -------------------------------------------------------------------------
    @property
    def content(self) -> dict:
        return self._config.get("content", {
            "default_topic": "Technology and Innovation",
            "script_style": "informative and engaging",
            "target_audience": "general",
            "language": "en",
            "max_scenes": 8,
            "min_scenes": 4,
        })

    # -------------------------------------------------------------------------
    # TTS Settings
    # -------------------------------------------------------------------------
    @property
    def tts(self) -> dict:
        return self._config.get("tts", {
            "voice": "en-US-ChristopherNeural",
            "rate": "+0%",
            "volume": "+0%",
            "pitch": "+0Hz",
        })

    # -------------------------------------------------------------------------
    # Video Settings
    # -------------------------------------------------------------------------
    @property
    def video(self) -> dict:
        return self._config.get("video", {
            "width": 1920,
            "height": 1080,
            "fps": 24,
            "format": "mp4",
            "codec": "libx264",
            "bitrate": "5000k",
            "background_music_volume": 0.08,
            "ken_burns_zoom": 1.15,
        })

    # -------------------------------------------------------------------------
    # Thumbnail Settings
    # -------------------------------------------------------------------------
    @property
    def thumbnail(self) -> dict:
        return self._config.get("thumbnail", {
            "width": 1280,
            "height": 720,
            "font_size": 60,
            "font_color": "#FFFFFF",
            "overlay_opacity": 150,
        })

    # -------------------------------------------------------------------------
    # Facebook Upload Settings
    # -------------------------------------------------------------------------
    @property
    def facebook(self) -> dict:
        return self._config.get("facebook", {
            "default_privacy": "EVERYONE",
        })

    # -------------------------------------------------------------------------
    # Path Helpers
    # -------------------------------------------------------------------------
    def get_path(self, key: str) -> Path:
        """Get the absolute path for a configured directory."""
        paths = self._config.get("paths", {})
        relative = paths.get(key, key)
        return self.root_dir / relative

    @property
    def ideas_dir(self) -> Path:
        return self.get_path("ideas")

    @property
    def scripts_dir(self) -> Path:
        return self.get_path("scripts")

    @property
    def audio_dir(self) -> Path:
        return self.get_path("audio")

    @property
    def images_dir(self) -> Path:
        return self.get_path("images")

    @property
    def videos_dir(self) -> Path:
        return self.get_path("videos")

    @property
    def thumbnails_dir(self) -> Path:
        return self.get_path("thumbnails")

    @property
    def logs_dir(self) -> Path:
        return self.get_path("logs")

    @property
    def temp_dir(self) -> Path:
        return self.get_path("temp")

    @property
    def music_dir(self) -> Path:
        return self.get_path("music")

    # -------------------------------------------------------------------------
    # Internal
    # -------------------------------------------------------------------------
    def _ensure_directories(self):
        """Create all output directories if they don't exist."""
        for key in ["ideas", "scripts", "audio", "images", "videos",
                     "thumbnails", "logs", "temp", "music"]:
            self.get_path(key).mkdir(parents=True, exist_ok=True)
