"""
The Blue Alliance API Client

Handles all interactions with The Blue Alliance (TBA) API for fetching
match information, team data, and video URLs.
"""

import logging
import os
import requests
from typing import Dict, List, Optional
from pathlib import Path


logger = logging.getLogger(__name__)


class TBAClient:
    """Client for The Blue Alliance API."""
    
    BASE_URL = "https://www.thebluealliance.com/api/v3"
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize TBA API client.
        
        Args:
            api_key: TBA API key. If not provided, will look for TBA_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("TBA_API_KEY")
        
        if not self.api_key:
            raise ValueError(
                "No TBA API key found. Set TBA_API_KEY environment variable.\n"
                "Get your API key at: https://www.thebluealliance.com/account"
            )
    
    def get_match_info(self, match_key: str) -> Dict:
        """
        Get match information from TBA.
        
        Args:
            match_key: Match key (e.g., '2025cave_f1m1')
            
        Returns:
            Dictionary with match data (teams, scores, videos, etc.)
        """
        logger.info(f"Fetching match info for {match_key} from TBA...")
        
        url = f"{self.BASE_URL}/match/{match_key}"
        headers = {"X-TBA-Auth-Key": self.api_key}
        
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            return data
        else:
            error_msg = f"Error: {response.status_code} - {response.text}"
            logger.error(error_msg)
            raise Exception(f"Invalid match key or API error: {match_key}")
    
    def get_match_video_url(self, match_key: str) -> str:
        """
        Get video URL for a match.
        
        Args:
            match_key: Match key
            
        Returns:
            YouTube video URL
        """
        logger.info(f"Fetching video URL for {match_key}...")
        
        match_info = self.get_match_info(match_key)
        videos = match_info.get("videos", [])
        
        if not videos:
            logger.warning(f"No videos found for match {match_key}")
            return ""
        
        # Get YouTube video key and construct URL
        video_key = videos[0].get("key", "")
        if video_key:
            return f"https://www.youtube.com/watch?v={video_key}"
        
        return videos[0].get("url", "")
    
    def get_team_info(self, team_number: int) -> Dict:
        """
        Get team information from TBA.
        
        Args:
            team_number: Team number (e.g., 1234)
            
        Returns:
            Dictionary with team data
        """
        logger.info(f"Fetching team info for {team_number} from TBA...")
        
        url = f"{self.BASE_URL}/team/frc{team_number}"
        headers = {"X-TBA-Auth-Key": self.api_key}
        
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"Could not fetch info for team {team_number}")
            return {
                "team_number": team_number,
                "nickname": f"Team {team_number}",
                "name": f"Team {team_number}"
            }

