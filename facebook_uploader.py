"""
facebook_uploader.py - Facebook Page Video Uploader
Uses the Facebook Graph API to upload videos to a Facebook Page.
Supports video title, description, and resumable uploads for large files.
"""

import os
import time
import json
import requests
from pathlib import Path

from config import Config
from logger import Logger


# Facebook Graph API base URL
GRAPH_API_URL = "https://graph.facebook.com/v19.0"

# Retry settings
MAX_RETRIES = 5
RETRIABLE_STATUS_CODES = [500, 502, 503, 504]


class FacebookUploader:
    """Uploads videos to a Facebook Page using the Graph API."""

    def __init__(self, config: Config):
        """
        Initialize the FacebookUploader.

        Args:
            config: Config object with Facebook API credentials.
        """
        self.config = config
        self.logger = Logger.get_logger("FacebookUploader")
        self.page_id = config.facebook_page_id
        self.access_token = config.facebook_page_access_token

    def upload(self, video_path: str, metadata: dict) -> dict:
        """
        Upload a video to a Facebook Page.

        Args:
            video_path: Absolute path to the video file.
            metadata: Dictionary with 'title' and 'description'.

        Returns:
            Dictionary with upload result including post ID and success status.
        """
        title = metadata.get("title", "Untitled Video")
        self.logger.info("Starting Facebook upload for: '%s'", title)

        # Validate video file
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        file_size = os.path.getsize(video_path)
        file_size_mb = file_size / (1024 * 1024)
        self.logger.info("Video file size: %.2f MB", file_size_mb)

        # Check credentials
        if not self.page_id or self.page_id == "your_facebook_page_id_here":
            self.logger.warning(
                "Facebook Page ID not configured. Skipping upload. "
                "Set FACEBOOK_PAGE_ID in your .env file."
            )
            return self._mock_upload_result(metadata)

        if not self.access_token or self.access_token == "your_facebook_page_access_token_here":
            self.logger.warning(
                "Facebook Page Access Token not configured. Skipping upload. "
                "Set FACEBOOK_PAGE_ACCESS_TOKEN in your .env file."
            )
            return self._mock_upload_result(metadata)

        try:
            # Use resumable upload for files > 1 MB, direct upload otherwise
            if file_size > 1 * 1024 * 1024:
                result = self._resumable_upload(video_path, metadata, file_size)
            else:
                result = self._direct_upload(video_path, metadata)

            return result

        except Exception as e:
            self.logger.error("Facebook upload failed: %s", e)
            return {
                "success": False,
                "error": str(e),
                "title": title,
            }

    # -------------------------------------------------------------------------
    # Direct Upload (small files < 1 MB)
    # -------------------------------------------------------------------------

    def _direct_upload(self, video_path: str, metadata: dict) -> dict:
        """
        Upload a video directly using a single POST request.
        Suitable for small video files.
        """
        self.logger.info("Using direct upload method.")

        url = f"{GRAPH_API_URL}/{self.page_id}/videos"

        title = metadata.get("title", "")[:255]
        description = self._build_description(metadata)

        with open(video_path, "rb") as video_file:
            files = {"source": (os.path.basename(video_path), video_file, "video/mp4")}
            params = {
                "access_token": self.access_token,
                "title": title,
                "description": description,
            }

            response = self._request_with_retry("POST", url, data=params, files=files)

        return self._parse_response(response, metadata)

    # -------------------------------------------------------------------------
    # Resumable Upload (large files)
    # -------------------------------------------------------------------------

    def _resumable_upload(self, video_path: str, metadata: dict, file_size: int) -> dict:
        """
        Upload a video using the Facebook Resumable Upload protocol.
        Handles large files by uploading in chunks.

        Flow:
          1. Start: POST to get upload_session_id
          2. Transfer: POST chunks until complete
          3. Finish: POST to publish the video
        """
        self.logger.info("Using resumable upload method (file size: %.2f MB).", file_size / (1024 * 1024))

        title = metadata.get("title", "")[:255]
        description = self._build_description(metadata)

        # ── Step 1: Initialize upload session ──
        self.logger.info("Step 1/3: Initializing upload session...")
        start_url = f"{GRAPH_API_URL}/{self.page_id}/videos"
        start_params = {
            "access_token": self.access_token,
            "upload_phase": "start",
            "file_size": file_size,
        }

        start_response = self._request_with_retry("POST", start_url, data=start_params)
        start_data = start_response.json()

        if "upload_session_id" not in start_data:
            error_msg = start_data.get("error", {}).get("message", "Unknown error")
            raise Exception(f"Failed to start upload session: {error_msg}")

        upload_session_id = start_data["upload_session_id"]
        video_id = start_data.get("video_id", "")
        self.logger.info("Upload session started. Session ID: %s, Video ID: %s", upload_session_id, video_id)

        # ── Step 2: Transfer video in chunks ──
        self.logger.info("Step 2/3: Transferring video data...")
        chunk_size = 4 * 1024 * 1024  # 4 MB chunks
        start_offset = 0

        with open(video_path, "rb") as video_file:
            while start_offset < file_size:
                # Read chunk
                video_file.seek(start_offset)
                chunk = video_file.read(chunk_size)

                transfer_url = f"{GRAPH_API_URL}/{self.page_id}/videos"
                transfer_params = {
                    "access_token": self.access_token,
                    "upload_phase": "transfer",
                    "upload_session_id": upload_session_id,
                    "start_offset": start_offset,
                }
                files = {"video_file_chunk": ("chunk", chunk, "application/octet-stream")}

                transfer_response = self._request_with_retry(
                    "POST", transfer_url, data=transfer_params, files=files
                )
                transfer_data = transfer_response.json()

                if "start_offset" in transfer_data:
                    new_offset = int(transfer_data["start_offset"])
                    progress = min(int((new_offset / file_size) * 100), 100)
                    self.logger.info("Upload progress: %d%%", progress)
                    start_offset = new_offset
                elif "error" in transfer_data:
                    error_msg = transfer_data["error"].get("message", "Chunk upload failed")
                    raise Exception(f"Chunk transfer failed: {error_msg}")
                else:
                    # Assume complete if no more offset returned
                    break

        # ── Step 3: Finish upload and publish ──
        self.logger.info("Step 3/3: Finishing upload and publishing...")
        finish_url = f"{GRAPH_API_URL}/{self.page_id}/videos"
        finish_params = {
            "access_token": self.access_token,
            "upload_phase": "finish",
            "upload_session_id": upload_session_id,
            "title": title,
            "description": description,
        }

        finish_response = self._request_with_retry("POST", finish_url, data=finish_params)
        finish_data = finish_response.json()

        if finish_data.get("success", False) or "id" in finish_data:
            final_video_id = finish_data.get("id", video_id)
            post_url = f"https://www.facebook.com/{self.page_id}/videos/{final_video_id}"

            self.logger.info("Upload complete! Video ID: %s", final_video_id)
            return {
                "success": True,
                "video_id": final_video_id,
                "url": post_url,
                "title": title,
                "platform": "facebook",
            }
        else:
            error_msg = finish_data.get("error", {}).get("message", "Finish phase failed")
            raise Exception(f"Upload finish failed: {error_msg}")

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------

    def _build_description(self, metadata: dict) -> str:
        """Build the Facebook post description from metadata."""
        description = metadata.get("description", "")

        # Append tags as hashtags
        tags = metadata.get("tags", [])
        if tags:
            hashtags = " ".join(f"#{tag.replace(' ', '')}" for tag in tags[:10])
            description = f"{description}\n\n{hashtags}"

        return description[:63206]  # Facebook's description limit

    def _request_with_retry(self, method: str, url: str, **kwargs) -> requests.Response:
        """Make an HTTP request with exponential backoff retry."""
        for attempt in range(MAX_RETRIES):
            try:
                response = requests.request(method, url, timeout=120, **kwargs)

                if response.status_code == 200:
                    return response

                if response.status_code in RETRIABLE_STATUS_CODES:
                    sleep_time = (2 ** attempt) + 1
                    self.logger.warning(
                        "Retriable HTTP %d. Retry %d/%d in %ds...",
                        response.status_code, attempt + 1, MAX_RETRIES, sleep_time,
                    )
                    time.sleep(sleep_time)
                    continue

                # Non-retriable error
                error_detail = ""
                try:
                    error_detail = response.json().get("error", {}).get("message", response.text[:200])
                except Exception:
                    error_detail = response.text[:200]

                raise Exception(
                    f"Facebook API error (HTTP {response.status_code}): {error_detail}"
                )

            except requests.exceptions.ConnectionError as e:
                if attempt < MAX_RETRIES - 1:
                    sleep_time = (2 ** attempt) + 1
                    self.logger.warning("Connection error. Retry %d/%d in %ds...", attempt + 1, MAX_RETRIES, sleep_time)
                    time.sleep(sleep_time)
                else:
                    raise Exception(f"Connection failed after {MAX_RETRIES} retries: {e}")

            except requests.exceptions.Timeout as e:
                if attempt < MAX_RETRIES - 1:
                    sleep_time = (2 ** attempt) + 1
                    self.logger.warning("Request timeout. Retry %d/%d in %ds...", attempt + 1, MAX_RETRIES, sleep_time)
                    time.sleep(sleep_time)
                else:
                    raise Exception(f"Request timed out after {MAX_RETRIES} retries: {e}")

        raise Exception(f"Request failed after {MAX_RETRIES} retries.")

    def _parse_response(self, response: requests.Response, metadata: dict) -> dict:
        """Parse the upload response from a direct upload."""
        data = response.json()

        if "id" in data:
            video_id = data["id"]
            post_url = f"https://www.facebook.com/{self.page_id}/videos/{video_id}"

            self.logger.info("Upload complete! Video ID: %s", video_id)
            return {
                "success": True,
                "video_id": video_id,
                "url": post_url,
                "title": metadata.get("title", ""),
                "platform": "facebook",
            }
        else:
            error_msg = data.get("error", {}).get("message", "Unknown upload error")
            self.logger.error("Upload failed: %s", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "title": metadata.get("title", ""),
                "platform": "facebook",
            }

    def _mock_upload_result(self, metadata: dict) -> dict:
        """Return a mock result when Facebook credentials are not configured."""
        return {
            "success": False,
            "mock": True,
            "message": (
                "Facebook upload skipped — credentials not configured. "
                "Set FACEBOOK_PAGE_ID and FACEBOOK_PAGE_ACCESS_TOKEN in .env. "
                "Video is ready for manual upload."
            ),
            "title": metadata.get("title", ""),
            "platform": "facebook",
        }
