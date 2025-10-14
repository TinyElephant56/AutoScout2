"""
Utility Functions

Common utilities for path management, logging, validation, etc.
"""

import logging
import re
from pathlib import Path
from typing import Optional


# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent


def get_data_path(subdir: str) -> Path:
    """
    Get path to a data subdirectory.
    
    Args:
        subdir: Subdirectory name (e.g., 'matches', 'detections', 'tracklets')
        
    Returns:
        Path to the data subdirectory
    """
    data_path = PROJECT_ROOT / "data" / subdir
    data_path.mkdir(parents=True, exist_ok=True)
    return data_path


def get_match_video_path(match_key: str) -> Path:
    """
    Get path to a match video file.
    
    Args:
        match_key: Match identifier
        
    Returns:
        Path to the match video file
    """
    return get_data_path("matches") / match_key / f"{match_key}.mp4"


def validate_match_key(match_key: str) -> bool:
    """
    Validate that a match key has the correct format.
    
    Expected format: YEAR + EVENT_CODE + _ + COMP_LEVEL + MATCH_NUMBER
    Examples: 2025cave_qm1, 2025cave_f1m1, 2024cmp_sf2m1
    
    Args:
        match_key: Match key to validate
        
    Returns:
        True if valid, False otherwise
    """
    # Pattern: year(4 digits) + event code + underscore + comp level + match info
    pattern = r'^\d{4}[a-z0-9]+_(qm|ef|qf|sf|f)\d+m?\d*$'
    return bool(re.match(pattern, match_key.lower()))


def setup_logging(verbose: bool = False) -> logging.Logger:
    """
    Setup logging configuration.
    
    Args:
        verbose: Enable verbose (DEBUG) logging
        
    Returns:
        Root logger
    """
    level = logging.DEBUG if verbose else logging.INFO
    
    # Configure logging format
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Return root logger
    return logging.getLogger()


def format_time(seconds: float) -> str:
    """
    Format seconds into human-readable time string.
    
    Args:
        seconds: Time in seconds
        
    Returns:
        Formatted string (e.g., "1m 23s")
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}m {secs}s"


def get_models_path() -> Path:
    """
    Get path to models directory.
    
    Returns:
        Path to models directory
    """
    models_path = PROJECT_ROOT / "models"
    models_path.mkdir(exist_ok=True)
    return models_path

