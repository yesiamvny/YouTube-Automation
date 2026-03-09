"""
main.py - Video Automation System Orchestrator
===============================================================================

PIPELINE (7 stages — NO upload):
    1. Pick or generate topic
    2. Generate script (Gemini AI)
    3. Generate voice narration (Edge-TTS)
    4. Generate scene images
    5. Create video (FFmpeg)
    6. Generate thumbnail
    7. Generate metadata (title, description, hashtags)

TOPIC AUTO-GENERATION:
    If the user does NOT pass --topic, the system automatically picks a
    devotional topic using a weighted daily strategy:
        40% — Trending devotional / viral bhakti themes
        30% — Upcoming Hindu festival content (within 30 days)
        30% — Evergreen deity / scripture content
    See topic_strategy.py for the full topic pools and festival calendar.

MANUAL TOPIC OVERRIDE:
    Pass --topic to use your own topic:
        python main.py --topic "Maa Durga Ki Mahima"

OUTPUT LOCATION:
    All outputs are saved in a structured folder under /output/:
        output/
            YYYY-MM-DD_topic-name/
                video.mp4          ← Final video
                thumbnail.png      ← YouTube/Facebook thumbnail
                script.txt         ← Full narration script
                metadata.txt       ← Title, description, hashtags

HOW TO MANUALLY UPLOAD:
    1. Open the output folder shown in the summary.
    2. Upload video.mp4 to your platform (YouTube / Facebook / Instagram).
    3. Copy-paste title and description from metadata.txt.
    4. Upload thumbnail.png as the custom thumbnail.
    5. Add the hashtags from metadata.txt into your post.

UPLOAD IS PERMANENTLY DISABLED:
    The --skip-upload flag is kept for backward compatibility but upload
    functionality has been fully removed. The system is local-only.

Usage:
    python main.py                              # Auto-pick devotional topic
    python main.py --topic "Hanuman Chalisa"    # Use specific topic
    python main.py --help                       # Show help
"""

import argparse
import sys
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

# Auto-configure Windows console to handle UTF-8
if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

from config import Config
from logger import Logger
from script_generator import ScriptGenerator
from voice_generator import VoiceGenerator
from image_generator import ImageGenerator
from video_creator import VideoCreator
from thumbnail_generator import ThumbnailGenerator
from metadata_generator import MetadataGenerator
from topic_strategy import TopicStrategy


class VideoAutomation:
    """
    Main orchestrator for the Video Automation System.

    Runs the full content pipeline (idea → video) and saves everything
    locally in a structured output folder. NO upload is performed.
    """

    def __init__(self, config: Config = None):
        """
        Initialize all pipeline modules.

        Args:
            config: Optional Config instance. Creates default if not provided.
        """
        self.config = config or Config()

        # Initialize logging
        Logger.setup(log_dir=str(self.config.logs_dir))
        self.logger = Logger.get_logger("VideoAutomation")

        # Initialize pipeline modules (NO uploader)
        self.topic_strategy = TopicStrategy()
        self.script_gen = ScriptGenerator(self.config)
        self.voice_gen = VoiceGenerator(self.config)
        self.image_gen = ImageGenerator(self.config)
        self.video_creator = VideoCreator(self.config)
        self.thumbnail_gen = ThumbnailGenerator(self.config)
        self.metadata_gen = MetadataGenerator(self.config)

        # Output root directory
        self.output_root = self.config.root_dir / "output"
        self.output_root.mkdir(parents=True, exist_ok=True)

    def run(self, topic: str = None, **kwargs) -> dict:
        """
        Execute the full automation pipeline (no upload).

        Args:
            topic: Optional topic string. If None, auto-picks using TopicStrategy.

        Returns:
            Dictionary with results from each pipeline stage.
        """
        start_time = time.time()
        results = {}

        self.logger.info("=" * 70)
        self.logger.info("VIDEO AUTOMATION PIPELINE STARTED")
        self.logger.info("=" * 70)
        self.logger.info("Timestamp: %s", datetime.now().isoformat())

        try:
            # --- STAGE 0: Resolve Topic ----------------------------------
            self.logger.info("-" * 50)
            if topic:
                # User provided a specific topic via --topic
                topic_category = "manual"
                self.logger.info("TOPIC: Manual override → '%s'", topic)
            else:
                # Auto-generate topic using weighted devotional strategy
                self.logger.info("TOPIC: Auto-generating using devotional strategy...")
                strategy_result = self.topic_strategy.pick_topic()
                topic = strategy_result["topic"]
                topic_category = strategy_result["category"]
                self.logger.info(
                    "TOPIC: Auto-selected [%s] → '%s'",
                    topic_category.upper(), topic,
                )

            results["topic"] = topic
            results["topic_category"] = topic_category

            # Create structured output folder: output/YYYY-MM-DD_topic-name/
            output_dir = self._create_output_dir(topic)
            results["output_dir"] = str(output_dir)
            self.logger.info("Output folder: %s", output_dir)

            # --- STAGE 1 & 2: Generate Script & Metadata -----------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 1 & 2/7: Generating Script & Metadata...")
            script = self.script_gen.generate(topic=topic)
            if not script:
                raise Exception("Failed to generate script.")
            results["script"] = script
            scene_count = len(script.get("scenes", []))
            self.logger.info("* Script generated with %d scenes.", scene_count)

            # --- STAGE 3: Generate Voice ---------------------------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 3/7: Generating Voice Narration...")
            audio_data = self.voice_gen.generate(script)
            results["audio"] = audio_data
            self.logger.info("* Voice narration generated.")

            # --- STAGE 4: Generate Images --------------------------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 4/7: Generating Scene Images...")
            image_paths = self.image_gen.generate(script)
            results["images"] = image_paths
            self.logger.info("* Generated %d scene images.", len(image_paths))

            # --- STAGE 5: Create Video -----------------------------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 5/7: Creating Video (FFmpeg)...")
            video_path = self.video_creator.create(script, image_paths, audio_data)
            results["video"] = video_path
            self.logger.info("* Video created: %s", video_path)

            # --- STAGE 6: Generate Thumbnail -----------------------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 6/7: Generating Thumbnail...")
            title = script.get("title", topic)
            thumbnail_path = self.thumbnail_gen.generate(title, image_paths)
            results["thumbnail"] = thumbnail_path
            self.logger.info("* Thumbnail generated.")

            # --- STAGE 7: Generate Metadata ------------------------------
            self.logger.info("-" * 50)
            self.logger.info("STAGE 7/7: Generating Metadata...")
            metadata = self.metadata_gen.generate(script)
            results["metadata"] = metadata
            self.logger.info("* Metadata generated.")

            # --- SAVE ALL OUTPUTS ----------------------------------------
            self.logger.info("-" * 50)
            self.logger.info("Saving outputs to: %s", output_dir)
            self._save_outputs(output_dir, results)
            self.logger.info("* All outputs saved to structured folder.")

            # --- CLEANUP -------------------------------------------------
            self.voice_gen.cleanup_temp_files()

        except Exception as e:
            self.logger.error("Pipeline failed: %s", e, exc_info=True)
            results["error"] = str(e)

        # --- SUMMARY -----------------------------------------------------
        elapsed = time.time() - start_time
        results["elapsed_seconds"] = round(elapsed, 2)

        self.logger.info("=" * 70)
        self.logger.info("PIPELINE COMPLETE — Total time: %.2f seconds", elapsed)
        self.logger.info("=" * 70)

        self._print_summary(results)
        return results

    # =========================================================================
    # Output Management
    # =========================================================================

    def _create_output_dir(self, topic: str) -> Path:
        """
        Create a structured output directory: output/YYYY-MM-DD_topic-name/

        Args:
            topic: The video topic string.

        Returns:
            Path to the created output directory.
        """
        date_str = datetime.now().strftime("%Y-%m-%d")
        # Sanitize topic for folder name
        safe_topic = re.sub(r'[^\w\s-]', '', topic).strip()
        safe_topic = re.sub(r'[\s]+', '-', safe_topic)[:60]
        folder_name = f"{date_str}_{safe_topic}"

        output_dir = self.output_root / folder_name
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    def _save_outputs(self, output_dir: Path, results: dict):
        """
        Copy/save all final outputs into the structured output folder.

        Saves:
            video.mp4       — Final video
            thumbnail.png   — Thumbnail image
            script.txt      — Full narration text
            metadata.txt    — Title, description, hashtags for manual upload
        """
        # 1. Copy video
        video_src = results.get("video")
        if video_src and os.path.exists(video_src):
            dest = output_dir / "video.mp4"
            shutil.copy2(video_src, dest)
            self.logger.info("Saved: %s", dest)

        # 2. Copy thumbnail
        thumb_src = results.get("thumbnail")
        if thumb_src and os.path.exists(thumb_src):
            dest = output_dir / "thumbnail.png"
            shutil.copy2(thumb_src, dest)
            self.logger.info("Saved: %s", dest)

        # 3. Save script as readable text
        script = results.get("script", {})
        script_path = output_dir / "script.txt"
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(f"TITLE: {script.get('title', 'Untitled')}\n")
            f.write(f"{'=' * 60}\n\n")
            f.write(f"INTRO:\n{script.get('intro', '')}\n\n")
            for scene in script.get("scenes", []):
                f.write(f"--- SCENE {scene.get('scene_number', '?')} ---\n")
                f.write(f"{scene.get('narration', '')}\n\n")
            f.write(f"OUTRO:\n{script.get('outro', '')}\n")
        self.logger.info("Saved: %s", script_path)

        # 4. Save metadata as readable text (for manual upload copy-paste)
        metadata = results.get("metadata", {})
        meta_path = output_dir / "metadata.txt"
        with open(meta_path, "w", encoding="utf-8") as f:
            f.write(f"TITLE:\n{metadata.get('title', 'Untitled')}\n\n")
            f.write(f"DESCRIPTION:\n{metadata.get('description', '')}\n\n")
            tags = metadata.get("tags", [])
            hashtags = " ".join(f"#{t.replace(' ', '')}" for t in tags)
            f.write(f"HASHTAGS:\n{hashtags}\n\n")
            f.write(f"{'=' * 60}\n")
            f.write(f"Topic Category: {results.get('topic_category', 'N/A').upper()}\n")
            f.write(f"Generated At:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Output Folder:  {output_dir}\n")
        self.logger.info("Saved: %s", meta_path)

        # 5. Copy logs for this run
        log_file = self.logger.handlers[0].baseFilename if self.logger.handlers and hasattr(self.logger.handlers[0], 'baseFilename') else None
        if log_file and os.path.exists(log_file):
            dest = output_dir / "logs.txt"
            shutil.copy2(log_file, dest)
            self.logger.info("Saved: %s", dest)

    # =========================================================================
    # Summary
    # =========================================================================

    def _print_summary(self, results: dict):
        """Print a human-readable pipeline summary."""
        print("\n" + "=" * 60)
        print("  [*] VIDEO AUTOMATION -- PIPELINE SUMMARY")
        print("=" * 60)

        category = results.get("topic_category", "N/A").upper()
        print(f"  [>] Topic:      {results.get('topic', 'N/A')}")
        print(f"  [>] Category:   {category}")

        if "script" in results:
            scenes = results["script"].get("scenes", [])
            print(f"  [+] Script:     {len(scenes)} scenes")

        if "audio" in results:
            print(f"  [+] Audio:      Generated")

        if "images" in results:
            print(f"  [+] Images:     {len(results['images'])} images")

        if "video" in results:
            print(f"  [+] Video:      Generated")

        if "thumbnail" in results:
            print(f"  [+] Thumbnail:  Generated")

        if "metadata" in results:
            tags = results["metadata"].get("tags", [])
            print(f"  [+] Metadata:   Title + description + {len(tags)} tags")

        output_dir = results.get("output_dir", "N/A")
        print(f"\n  [FOLDER] OUTPUT: {output_dir}")
        print(f"      |-- video.mp4")
        print(f"      |-- thumbnail.png")
        print(f"      |-- script.txt")
        print(f"      |-- metadata.txt")
        print(f"      +-- logs.txt")

        if "error" in results:
            print(f"\n  [ERROR] {results['error']}")

        print(f"\n  [TIME] Total: {results.get('elapsed_seconds', 0)} seconds")
        print("=" * 60)

        # Manual upload instructions
        print("\n  [UPLOAD MANUALLY]:")
        print("     1. Open the output folder above")
        print("     2. Upload video.mp4 to YouTube / Facebook / Instagram")
        print("     3. Copy title & description from metadata.txt")
        print("     4. Set thumbnail.png as custom thumbnail")
        print("     5. Paste hashtags from metadata.txt")
        print("=" * 60 + "\n")


# =============================================================================
# CLI Entry Point
# =============================================================================

def main():
    """
    CLI entry point.

    Usage:
        python main.py                              # Auto-pick devotional topic
        python main.py --topic "Hanuman Chalisa"    # Use your own topic
        python main.py --skip-upload                # (no-op, upload is disabled)
    """
    parser = argparse.ArgumentParser(
        description="Video Automation System — Generate devotional videos locally.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py                            Auto-pick a devotional topic\n"
            "  python main.py --topic 'Maa Durga Ki Mahima'  Use a specific topic\n"
            "  python main.py --skip-upload              Same as above (upload is disabled)\n"
            "\n"
            "Output is saved to: output/YYYY-MM-DD_topic-name/\n"
        ),
    )

    parser.add_argument(
        "--topic", "-t",
        type=str,
        default=None,
        help="Video topic. If omitted, system auto-picks a devotional topic.",
    )
    parser.add_argument(
        "--skip-upload", "-s",
        action="store_true",
        default=False,
        help="(No-op) Upload is permanently disabled. Kept for backward compatibility.",
    )
    parser.add_argument(
        "--config", "-c",
        type=str,
        default=None,
        help="Path to custom config.json file.",
    )

    args = parser.parse_args()

    # Initialize system
    config = Config(config_path=args.config)
    automation = VideoAutomation(config=config)

    # Run pipeline (upload is always disabled)
    results = automation.run(topic=args.topic)

    # Exit with appropriate code
    sys.exit(0 if "error" not in results else 1)


if __name__ == "__main__":
    main()
