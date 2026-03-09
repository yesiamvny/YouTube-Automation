"""
thumbnail_generator.py - YouTube Thumbnail Generator
Creates eye-catching thumbnails using Pillow.
Composites title text over the first scene image with gradient overlay and bold styling.
"""

from pathlib import Path
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

from config import Config
from logger import Logger


class ThumbnailGenerator:
    """Generates YouTube-style thumbnails from scene images."""

    def __init__(self, config: Config):
        """
        Initialize the ThumbnailGenerator.
        
        Args:
            config: Config object with thumbnail settings.
        """
        self.config = config
        self.logger = Logger.get_logger("ThumbnailGenerator")
        self.output_dir = config.thumbnails_dir

        thumb_cfg = config.thumbnail
        self.width = thumb_cfg.get("width", 1280)
        self.height = thumb_cfg.get("height", 720)
        self.font_size = thumb_cfg.get("font_size", 60)
        self.font_color = thumb_cfg.get("font_color", "#FFFFFF")
        self.overlay_opacity = thumb_cfg.get("overlay_opacity", 150)

    def generate(self, title: str, image_paths: list) -> str:
        """
        Generate a thumbnail for the video.
        
        Args:
            title: Video title to display on the thumbnail.
            image_paths: List of scene image paths (uses the first one).
        
        Returns:
            Path to the generated thumbnail file.
        """
        self.logger.info("Generating thumbnail for: '%s'", title)

        # Use the first scene image as the base
        base_image_path = image_paths[0] if image_paths else None

        if base_image_path and Path(base_image_path).exists():
            base_img = Image.open(base_image_path)
        else:
            self.logger.warning("No base image found. Creating solid background.")
            base_img = Image.new("RGB", (self.width, self.height), (30, 30, 60))

        # Resize and crop to thumbnail dimensions
        thumbnail = self._resize_and_crop(base_img)

        # Enhance the image (increase contrast and saturation for YouTube appeal)
        thumbnail = self._enhance_image(thumbnail)

        # Add gradient overlay
        thumbnail = self._add_gradient_overlay(thumbnail)

        # Add title text
        thumbnail = self._add_title_text(thumbnail, title)

        # Add subtle border glow
        thumbnail = self._add_border_accent(thumbnail)

        # Save thumbnail
        output_path = self._save_thumbnail(thumbnail, title)
        self.logger.info("Thumbnail saved: %s", output_path)

        return str(output_path)

    def _resize_and_crop(self, img: Image.Image) -> Image.Image:
        """Resize and center-crop image to thumbnail dimensions."""
        target_ratio = self.width / self.height
        img_ratio = img.width / img.height

        if img_ratio > target_ratio:
            # Image is wider — scale by height, crop width
            new_height = self.height
            new_width = int(img.width * (self.height / img.height))
        else:
            # Image is taller — scale by width, crop height
            new_width = self.width
            new_height = int(img.height * (self.width / img.width))

        img = img.resize((new_width, new_height), Image.LANCZOS)

        # Center crop
        left = (new_width - self.width) // 2
        top = (new_height - self.height) // 2
        img = img.crop((left, top, left + self.width, top + self.height))

        return img

    def _enhance_image(self, img: Image.Image) -> Image.Image:
        """Enhance image contrast, saturation, and brightness for thumbnail pop."""
        # Boost contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.3)

        # Boost saturation
        enhancer = ImageEnhance.Color(img)
        img = enhancer.enhance(1.4)

        # Slight brightness boost
        enhancer = ImageEnhance.Brightness(img)
        img = enhancer.enhance(1.05)

        return img

    def _add_gradient_overlay(self, img: Image.Image) -> Image.Image:
        """Add a dark-to-transparent gradient overlay from the bottom."""
        overlay = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Bottom gradient (for text readability)
        gradient_height = self.height // 2
        for y in range(gradient_height):
            alpha = int(self.overlay_opacity * (y / gradient_height))
            draw.line(
                [(0, self.height - gradient_height + y), (self.width, self.height - gradient_height + y)],
                fill=(0, 0, 0, alpha),
            )

        # Top-left corner gradient for branding area
        for y in range(100):
            alpha = int(80 * (1 - y / 100))
            draw.line([(0, y), (self.width, y)], fill=(0, 0, 0, alpha))

        img = img.convert("RGBA")
        img = Image.alpha_composite(img, overlay)
        return img.convert("RGB")

    def _add_title_text(self, img: Image.Image, title: str) -> Image.Image:
        """Add bold title text with shadow effect on the thumbnail."""
        draw = ImageDraw.Draw(img)

        # Load font
        try:
            font = ImageFont.truetype("arialbd.ttf", self.font_size)
        except (IOError, OSError):
            try:
                font = ImageFont.truetype("arial.ttf", self.font_size)
            except (IOError, OSError):
                font = ImageFont.load_default()

        # Word-wrap the title
        lines = self._word_wrap(draw, title, font, max_width=self.width - 100)

        # Calculate total text block height
        line_height = self.font_size + 10
        total_height = len(lines) * line_height
        start_y = self.height - total_height - 50  # Position from bottom

        for i, line in enumerate(lines):
            y = start_y + i * line_height

            # Calculate centered X
            bbox = draw.textbbox((0, 0), line, font=font)
            text_width = bbox[2] - bbox[0]
            x = (self.width - text_width) // 2

            # Draw shadow (multiple passes for thickness)
            shadow_offsets = [(3, 3), (2, 2), (-1, -1), (1, -1), (-1, 1)]
            for sx, sy in shadow_offsets:
                draw.text((x + sx, y + sy), line, fill=(0, 0, 0), font=font)

            # Draw main text
            draw.text((x, y), line, fill=self.font_color, font=font)

        return img

    def _add_border_accent(self, img: Image.Image) -> Image.Image:
        """Add a subtle colored accent border at the bottom."""
        draw = ImageDraw.Draw(img)
        accent_color = (255, 70, 70)  # YouTube-red accent
        border_height = 5
        draw.rectangle(
            [(0, self.height - border_height), (self.width, self.height)],
            fill=accent_color,
        )
        return img

    def _word_wrap(self, draw, text: str, font, max_width: int) -> list:
        """Wrap text to fit within max_width."""
        words = text.split()
        lines = []
        current_line = ""

        for word in words:
            test_line = f"{current_line} {word}".strip()
            bbox = draw.textbbox((0, 0), test_line, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word

        if current_line:
            lines.append(current_line)

        return lines if lines else [text]

    def _save_thumbnail(self, img: Image.Image, title: str) -> Path:
        """Save thumbnail to the output directory."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in title)[:40]
        filename = f"thumb_{safe_title}_{timestamp}.png"
        filepath = self.output_dir / filename

        img.save(filepath, "PNG", quality=95)
        return filepath
