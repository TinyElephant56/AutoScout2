#!/usr/bin/env python3
"""
AutoScout CLI - Computer Vision System for FRC Match Analysis

Usage examples:
    python cli.py --get-match --key 2025cave_f1m1
    python cli.py --detections --live --key 2025cave_f1m1
    python cli.py --get-match --detections --tracklets --key 2025cave_f1m1
"""

import argparse
import sys
from pathlib import Path

# Add autoscout module to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables from .env file
import load_env

from autoscout.match_downloader import MatchDownloader
from autoscout.detector import RobotDetector
from autoscout.tracklets import TrackletGenerator
from autoscout.kalman_tracklets import KalmanTrackletGenerator
from autoscout.corner_calibration import CornerCalibrator
from autoscout.utils import setup_logging, validate_match_key


def main():
    parser = argparse.ArgumentParser(
        description="AutoScout - FRC Computer Vision Match Analysis System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --get-match --key 2025cave_f1m1
  %(prog)s --detections --live --key 2025cave_f1m1
  %(prog)s --detections --video --key 2025cave_f1m1
  %(prog)s --detections --video --live --key 2025cave_f1m1
  %(prog)s --tracklets --live --key 2025cave_f1m1
  %(prog)s --tracklets --video --key 2025cave_f1m1
  %(prog)s --kalman-tracklets --live --key 2025cave_f1m1
  %(prog)s --kalman-tracklets --video --key 2025cave_f1m1
  %(prog)s --get-match --detections --tracklets --key 2025cave_f1m1
        """
    )
    
    # Required argument
    parser.add_argument(
        '--key',
        type=str,
        required=True,
        help='Match key (e.g., 2025cave_f1m1)'
    )
    
    # Pipeline stages
    parser.add_argument(
        '--get-match',
        action='store_true',
        help='Download match video and information from The Blue Alliance'
    )
    
    parser.add_argument(
        '--detections',
        action='store_true',
        help='Run robot detection on match video'
    )
    
    parser.add_argument(
        '--tracklets',
        action='store_true',
        help='Generate tracklets from detections (distance-based)'
    )
    
    parser.add_argument(
        '--kalman-tracklets',
        action='store_true',
        help='Generate tracklets using Kalman filtering (smoother paths)'
    )
    
    parser.add_argument(
        '--corners',
        action='store_true',
        help='Interactive corner calibration for perspective transform'
    )
    
    # Output options
    parser.add_argument(
        '--live',
        action='store_true',
        help='Show live progress window during processing'
    )
    
    parser.add_argument(
        '--video',
        action='store_true',
        help='Generate output video with visualizations'
    )
    
    # Additional options
    parser.add_argument(
        '--duration',
        type=float,
        help='Duration in seconds to track from start (e.g., --duration 10 for first 10 seconds)'
    )
    
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    
    parser.add_argument(
        '--force',
        '-f',
        action='store_true',
        help='Force reprocessing even if outputs exist'
    )
    
    args = parser.parse_args()
    
    # Setup logging
    logger = setup_logging(verbose=args.verbose)
    
    # Validate match key
    if not validate_match_key(args.key):
        logger.error(f"Invalid match key format: {args.key}")
        sys.exit(1)
    
    logger.info(f"AutoScout - Processing match: {args.key}")
    
    try:
        # Corner calibration mode (standalone)
        if args.corners:
            logger.info("Starting interactive corner calibration...")
            calibrator = CornerCalibrator(args.key)
            success = calibrator.run_calibration()
            
            if success:
                logger.info("✓ Corner calibration completed successfully!")
            else:
                logger.info("Corner calibration cancelled")
            
            # Exit after calibration (don't run other stages)
            sys.exit(0)
        
        # Stage 1: Download match
        if args.get_match:
            logger.info("Stage 1: Downloading match video and information...")
            downloader = MatchDownloader(args.key)
            downloader.download_match_info()
            downloader.download_match_video()
            logger.info("✓ Match download complete")
        
        # Stage 2: Run detections
        if args.detections:
            logger.info("Stage 2: Running robot detections...")
            detector = RobotDetector(
                match_key=args.key,
                show_live=args.live,
                save_video=args.video,
                force=args.force,
                duration=args.duration
            )
            detector.run_detections()
            logger.info("✓ Detections complete")
        
        # Stage 3: Generate tracklets
        if args.tracklets:
            logger.info("Stage 3: Generating tracklets...")
            tracklet_gen = TrackletGenerator(
                match_key=args.key,
                show_live=args.live,
                save_video=args.video,
                force=args.force
            )
            tracklet_gen.generate_tracklets()
            logger.info("✓ Tracklets complete")
        
        # Stage 3 (alt): Generate Kalman tracklets
        if args.kalman_tracklets:
            logger.info("Stage 3: Generating Kalman tracklets...")
            kalman_gen = KalmanTrackletGenerator(
                match_key=args.key,
                show_live=args.live,
                save_video=args.video,
                force=args.force
            )
            kalman_gen.generate_tracklets()
            logger.info("✓ Kalman tracklets complete")
        
        # If no stages specified, show help
        if not any([args.get_match, args.detections, args.tracklets, args.kalman_tracklets, args.corners]):
            parser.print_help()
            sys.exit(1)
        
        logger.info("✓ All requested operations completed successfully!")
        
    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        logger.error("Make sure to run --get-match first to download the match video")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error during processing: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

