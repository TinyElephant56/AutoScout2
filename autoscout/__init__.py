"""
AutoScout - Computer Vision System for FRC Match Analysis

A comprehensive system for tracking robots throughout FRC matches using
computer vision, bumper number recognition, and trajectory analysis.
"""

__version__ = "0.1.0"
__author__ = "AutoScout Team"

from .match_downloader import MatchDownloader
from .detector import RobotDetector
from .tracklets import TrackletGenerator

__all__ = [
    "MatchDownloader",
    "RobotDetector",
    "TrackletGenerator",
]

