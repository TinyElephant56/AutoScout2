"""
Match Downloader Module

Handles downloading match videos and information from The Blue Alliance API.
"""

import logging
import json
from pathlib import Path
from typing import Dict, Optional, Callable
import yt_dlp

from .tba_api import TBAClient
from .utils import get_data_path


logger = logging.getLogger(__name__)


class MatchDownloader:
    """Downloads match videos and metadata from TBA."""
    
    def __init__(self, match_key: str, log_func: Optional[Callable] = None):
        """
        Initialize match downloader.
        
        Args:
            match_key: Match identifier (e.g., '2025cave_f1m1')
            log_func: Optional custom logging function for progress updates
        """
        self.match_key = match_key
        self.tba_client = TBAClient()
        self.match_dir = get_data_path("matches") / match_key
        self.match_dir.mkdir(parents=True, exist_ok=True)
        self.log_func = log_func or logger.info
        
    def download_match_info(self) -> Dict:
        """
        Download match information from TBA.
        
        Returns:
            Dictionary containing match metadata (teams, scores, etc.)
        """
        logger.info(f"Downloading match info for {self.match_key}...")
        
        # Get full match data from TBA
        match_data = self.tba_client.get_match_info(self.match_key)
        
        # Format the data with detailed score breakdowns
        formatted_data = self._format_match_data(match_data)
        
        # Save formatted match info to JSON
        info_path = self.match_dir / f"{self.match_key}_data.json"
        with open(info_path, 'w') as f:
            json.dump(formatted_data, f, indent=2)
        
        logger.info(f"Successfully saved match data to \033[32m{info_path}\033[0m")
        return formatted_data
    
    def _format_match_data(self, data: Dict) -> Dict:
        """
        Format raw TBA match data into structured format.
        
        Args:
            data: Raw match data from TBA
            
        Returns:
            Formatted match data dictionary
        """
        # Extract video URL
        video_url = ""
        if data.get('videos') and len(data['videos']) > 0:
            video_key = data['videos'][0].get('key', '')
            if video_key:
                video_url = f"https://www.youtube.com/watch?v={video_key}"
        
        # Build formatted data structure
        formatted_data = {
            'url': video_url,
            'comp': data.get('event_key', ''),
            'match_key': self.match_key,
        }
        
        # Add alliance data with score breakdowns
        for alliance_color in ['blue', 'red']:
            alliance_data = data.get('alliances', {}).get(alliance_color, {})
            score_breakdown = data.get('score_breakdown', {}).get(alliance_color, {})
            
            formatted_data[alliance_color] = {
                'numbers': alliance_data.get('team_keys', []),
                'score': score_breakdown.get('totalPoints', 0),
                # FRC 2025 Reefscape specific scoring
                'netAlgaeCount': score_breakdown.get('netAlgaeCount', 0),
                'wallAlgaeCount': score_breakdown.get('wallAlgaeCount', 0),
                'teleopCoralCount': score_breakdown.get('teleopCoralCount', 0),
                'autoCoralCount': score_breakdown.get('autoCoralCount', 0),
                'foulCount': score_breakdown.get('foulCount', 0),
                'autoMobilityPoints': score_breakdown.get('autoMobilityPoints', 0),
                'increments': {}
            }
        
        return formatted_data
    
    def download_match_video(self) -> Path:
        """
        Download match video from YouTube using yt-dlp.
        
        Returns:
            Path to downloaded video file
        """
        logger.info("Starting video download...")
        
        # Load match data to get video URL
        data_path = self.match_dir / f"{self.match_key}_data.json"
        if not data_path.exists():
            raise FileNotFoundError(
                f"Match data not found at {data_path}\n"
                "Run download_match_info() first."
            )
        
        with open(data_path, 'r') as f:
            match_data = json.load(f)
        
        video_url = match_data.get('url')
        if not video_url:
            raise ValueError(f"No video URL found for match {self.match_key}")
        
        # Set up output path
        video_path = self.match_dir / f"{self.match_key}.mp4"
        
        # Configure yt-dlp options
        ydl_opts = {
            'format': 'bestvideo+bestaudio/best',
            'outtmpl': str(video_path),
            'merge_output_format': 'mp4',
            'logger': self._YTDLPLogger(self.log_func),
            'progress_hooks': [self._download_progress_hook],
            'no_color': True,
        }
        
        # Download the video
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([video_url])
        
        logger.info(f"Downloaded video to \033[32m{video_path}\033[0m")
        return video_path
    
    def _download_progress_hook(self, d: Dict):
        """
        Progress hook for yt-dlp downloads.
        
        Args:
            d: Progress dictionary from yt-dlp
        """
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '').strip()
            speed = d.get('_speed_str', '').strip()
            eta = d.get('_eta_str', '').strip()
            self.log_func(f"{self.match_key}: {percent} at {speed}, ETA {eta}")
        elif d['status'] == 'finished':
            self.log_func(f"{self.match_key}: Download complete.")
    
    class _YTDLPLogger:
        """Custom logger for yt-dlp."""
        
        def __init__(self, log_func: Callable):
            self.log_func = log_func
        
        def debug(self, msg):
            # Suppress debug messages
            pass
        
        def warning(self, msg):
            self.log_func(f"WARNING: {msg}")
        
        def error(self, msg):
            self.log_func(f"ERROR: {msg}")

