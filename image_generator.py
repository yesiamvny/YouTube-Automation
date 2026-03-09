"""
image_generator.py - Scene Image Generator
Generates images for each scene in the script.
Supports placeholder images (Pillow) and API stubs for Leonardo AI, Bing, Stable Diffusion.
"""

import os
import random
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from config import Config
from logger import Logger


class ImageGenerator:
    """Generates images for video scenes using AI APIs or placeholders."""

    def __init__(self, config: Config):
        """
        Initialize the ImageGenerator.
        
        Args:
            config: Config object with image settings.
        """
        self.config = config
        self.logger = Logger.get_logger("ImageGenerator")
        self.output_dir = config.images_dir
        self.width = config.video.get("width", 1920)
        self.height = config.video.get("height", 1080)

    def generate(self, script: dict) -> list:
        """
        Generate images for all scenes in the script.
        
        Args:
            script: Script dictionary containing 'scenes' with 'image_prompt'.
        
        Returns:
            List of absolute paths to generated image files.
        """
        scenes = script.get("scenes", [])
        self.logger.info("Generating images for %d scenes.", len(scenes))

        provider = self.config.image_api_provider
        image_paths = []

        for scene in scenes:
            scene_num = scene.get("scene_number", 0)
            prompt = scene.get("image_prompt", f"Scene {scene_num}")

            self.logger.info("Generating image for scene %d...", scene_num)

            try:
                if provider == "leonardo":
                    path = self._generate_with_leonardo(prompt, scene_num)
                elif provider == "bing":
                    path = self._generate_with_bing(prompt, scene_num)
                elif provider == "stable_diffusion":
                    path = self._generate_with_stable_diffusion(prompt, scene_num)
                else:
                    # Default: generate a styled placeholder with Pillow
                    path = self._generate_placeholder(prompt, scene_num)

                image_paths.append(str(path))
                self.logger.info("Scene %d image saved: %s", scene_num, path)

            except Exception as e:
                self.logger.error("Image generation failed for scene %d: %s", scene_num, e)
                # Generate placeholder as fallback
                path = self._generate_placeholder(prompt, scene_num)
                image_paths.append(str(path))

        self.logger.info("Generated %d images total.", len(image_paths))
        return image_paths

    # -------------------------------------------------------------------------
    # Provider Implementations
    # -------------------------------------------------------------------------

    def _generate_with_leonardo(self, prompt: str, scene_num: int) -> Path:
        """
        Generate image using Leonardo AI API.
        
        TODO: Implement actual Leonardo AI API integration.
        API Docs: https://docs.leonardo.ai/
        """
        self.logger.info("[Leonardo AI] Placeholder - implement API call here.")
        # ---- Leonardo AI Integration Point ----
        # 1. POST to https://cloud.leonardo.ai/api/rest/v1/generations
        # 2. Headers: { "Authorization": "Bearer <API_KEY>" }
        # 3. Body: { "prompt": prompt, "width": self.width, "height": self.height }
        # 4. Poll for result, download image
        # ---- End Integration Point ----
        return self._generate_placeholder(prompt, scene_num)

    def _generate_with_bing(self, prompt: str, scene_num: int) -> Path:
        """
        Generate image using Bing Image Creator.
        
        TODO: Implement Bing Image Creator integration.
        """
        self.logger.info("[Bing] Placeholder - implement API call here.")
        # ---- Bing Image Creator Integration Point ----
        # 1. Use requests to interact with Bing Image Creator
        # 2. Submit prompt and retrieve generated image URL
        # 3. Download and save image
        # ---- End Integration Point ----
        return self._generate_placeholder(prompt, scene_num)

    def _generate_with_stable_diffusion(self, prompt: str, scene_num: int) -> Path:
        """
        Generate image using Stable Diffusion API.
        
        TODO: Implement Stable Diffusion API integration.
        API Docs: https://platform.stability.ai/docs/api
        """
        self.logger.info("[Stable Diffusion] Placeholder - implement API call here.")
        # ---- Stable Diffusion Integration Point ----
        # 1. POST to https://api.stability.ai/v1/generation/stable-diffusion-xl/text-to-image
        # 2. Headers: { "Authorization": "Bearer <API_KEY>" }
        # 3. Body: { "text_prompts": [{"text": prompt}], "width": 1024, "height": 1024 }
        # 4. Decode base64 response and save image
        # ---- End Integration Point ----
        return self._generate_placeholder(prompt, scene_num)

    # -------------------------------------------------------------------------
    # Placeholder Generator (Pillow-based)
    # -------------------------------------------------------------------------

    def _generate_placeholder(self, prompt: str, scene_num: int) -> Path:
        """
        Generate a visually appealing placeholder image using Pillow.
        Creates a gradient background with the scene info overlaid.
        """
        # Create gradient background with random color scheme
        img = Image.new("RGB", (self.width, self.height))
        draw = ImageDraw.Draw(img)

        # Generate a pleasing gradient
        color_schemes = [
            ((20, 30, 80), (80, 40, 120)),      # Deep blue to purple
            ((10, 50, 60), (20, 120, 100)),      # Dark teal to green
            ((60, 20, 40), (140, 50, 70)),       # Dark wine to rose
            ((10, 30, 50), (40, 80, 130)),       # Navy to ocean blue
            ((40, 20, 60), (100, 40, 100)),      # Deep violet to magenta
            ((20, 40, 30), (60, 100, 50)),       # Forest dark to green
        ]
        color1, color2 = random.choice(color_schemes)

        for y in range(self.height):
            ratio = y / self.height
            r = int(color1[0] + (color2[0] - color1[0]) * ratio)
            g = int(color1[1] + (color2[1] - color1[1]) * ratio)
            b = int(color1[2] + (color2[2] - color1[2]) * ratio)
            draw.line([(0, y), (self.width, y)], fill=(r, g, b))

        # Add subtle grid pattern
        grid_color = (255, 255, 255, 15)
        for x in range(0, self.width, 60):
            draw.line([(x, 0), (x, self.height)], fill=(*color2, 30), width=1)
        for y in range(0, self.height, 60):
            draw.line([(0, y), (self.width, y)], fill=(*color2, 30), width=1)

        # Add scene number badge
        try:
            font_large = ImageFont.truetype("arial.ttf", 72)
            font_medium = ImageFont.truetype("arial.ttf", 28)
            font_small = ImageFont.truetype("arial.ttf", 20)
        except (IOError, OSError):
            font_large = ImageFont.load_default()
            font_medium = font_large
            font_small = font_large

        # Scene number in center
        scene_text = f"SCENE {scene_num}"
        bbox = draw.textbbox((0, 0), scene_text, font=font_large)
        text_width = bbox[2] - bbox[0]
        text_x = (self.width - text_width) // 2
        text_y = self.height // 2 - 60

        # Text shadow
        draw.text((text_x + 3, text_y + 3), scene_text, fill=(0, 0, 0, 150), font=font_large)
        draw.text((text_x, text_y), scene_text, fill=(255, 255, 255), font=font_large)

        # Prompt text (truncated) below scene number
        short_prompt = prompt[:80] + "..." if len(prompt) > 80 else prompt
        bbox = draw.textbbox((0, 0), short_prompt, font=font_small)
        text_width = bbox[2] - bbox[0]
        prompt_x = (self.width - text_width) // 2
        draw.text(
            (prompt_x, text_y + 100),
            short_prompt,
            fill=(200, 200, 200),
            font=font_small,
        )

        # Add label at top
        label = "[ PLACEHOLDER IMAGE — Replace with AI-generated image ]"
        bbox = draw.textbbox((0, 0), label, font=font_medium)
        label_width = bbox[2] - bbox[0]
        draw.text(
            ((self.width - label_width) // 2, 30),
            label,
            fill=(180, 180, 180),
            font=font_medium,
        )

        # Save image
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"scene_{scene_num:03d}_{timestamp}.png"
        filepath = self.output_dir / filename
        img.save(filepath, "PNG", quality=95)

        return filepath
