"""
Corner Calibration Tool

Interactive tool for selecting corner points to create perspective transform
configurations for new events.
"""

import json
import logging
from pathlib import Path
from typing import List, Tuple, Dict
import cv2
import numpy as np

from .utils import get_data_path, get_match_video_path


logger = logging.getLogger(__name__)


class CornerCalibrator:
    """Interactive tool for calibrating camera corners."""
    
    FRAME_TIME = 8.0  # Use frame at 8 seconds
    
    CORNER_INSTRUCTIONS = {
        'full': [
            "Click TOP-LEFT corner of full field view",
            "Click TOP-RIGHT corner of full field view",
            "Click BOTTOM-RIGHT corner of full field view",
            "Click BOTTOM-LEFT corner of full field view"
        ],
        'left': [
            "Click TOP-LEFT corner of LEFT side view",
            "Click TOP-RIGHT corner of LEFT side view",
            "Click BOTTOM-RIGHT corner of LEFT side view",
            "Click BOTTOM-LEFT corner of LEFT side view"
        ],
        'right': [
            "Click TOP-LEFT corner of RIGHT side view",
            "Click TOP-RIGHT corner of RIGHT side view",
            "Click BOTTOM-RIGHT corner of RIGHT side view",
            "Click BOTTOM-LEFT corner of RIGHT side view"
        ]
    }
    
    def __init__(self, match_key: str):
        """
        Initialize corner calibrator.
        
        Args:
            match_key: Match key to calibrate (e.g., '2025cave_qm2')
        """
        self.match_key = match_key
        self.event_key = match_key.rsplit('_', 1)[0]
        
        self.video_path = get_match_video_path(match_key)
        
        # Storage for clicked points
        self.current_corners: List[Tuple[int, int]] = []
        self.all_corners: Dict[str, List[List[int]]] = {}
        
        # Current calibration stage
        self.current_stage = 'full'  # full, left, right
        self.stage_index = 0
        
        # Display frame
        self.frame = None
        self.display_frame = None
        
        # Window name
        self.window_name = "AutoScout - Corner Calibration"
        
    def run_calibration(self):
        """Run the interactive calibration process."""
        # Load frame at 8 seconds
        self.frame = self._load_calibration_frame()
        if self.frame is None:
            raise RuntimeError(f"Could not load frame from video: {self.video_path}")
        
        logger.info(f"Starting corner calibration for event: {self.event_key}")
        logger.info("Press ESC to cancel, ENTER to confirm current view")
        
        # Create window and set mouse callback
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window_name, 1280, 720)
        cv2.setMouseCallback(self.window_name, self._mouse_callback)
        
        # Calibration loop
        while True:
            self._update_display()
            cv2.imshow(self.window_name, self.display_frame)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == 27:  # ESC - cancel
                logger.info("Calibration cancelled by user")
                cv2.destroyAllWindows()
                return False
            
            elif key == 13:  # ENTER - confirm current view
                if len(self.current_corners) == 4:
                    self._save_current_corners()
                    
                    # Move to next stage
                    if self.current_stage == 'full':
                        self.current_stage = 'left'
                        self.current_corners = []
                        logger.info("Full field corners saved. Moving to left side view...")
                    elif self.current_stage == 'left':
                        self.current_stage = 'right'
                        self.current_corners = []
                        logger.info("Left side corners saved. Moving to right side view...")
                    elif self.current_stage == 'right':
                        # All done!
                        self._save_configuration()
                        cv2.destroyAllWindows()
                        return True
                else:
                    logger.warning(f"Need 4 corners, only have {len(self.current_corners)}")
            
            elif key == ord('u'):  # Undo last point
                if self.current_corners:
                    self.current_corners.pop()
                    logger.info(f"Removed last corner. {len(self.current_corners)} corners remaining")
        
        cv2.destroyAllWindows()
        return True
    
    def _load_calibration_frame(self) -> np.ndarray:
        """Load frame at calibration time (8 seconds)."""
        if not self.video_path.exists():
            raise FileNotFoundError(f"Match video not found: {self.video_path}")
        
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            return None
        
        # Get FPS and calculate frame number
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_number = int(self.FRAME_TIME * fps)
        
        # Seek to frame
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            return None
        
        logger.info(f"Loaded calibration frame at {self.FRAME_TIME}s (frame {frame_number})")
        return frame
    
    def _mouse_callback(self, event, x, y, flags, param):
        """Handle mouse clicks for corner selection."""
        if event == cv2.EVENT_LBUTTONDOWN:
            if len(self.current_corners) < 4:
                self.current_corners.append((x, y))
                logger.info(f"Corner {len(self.current_corners)}/4 marked at ({x}, {y})")
    
    def _update_display(self):
        """Update display frame with instructions and marked corners."""
        self.display_frame = self.frame.copy()
        
        # Draw existing corners
        for i, (x, y) in enumerate(self.current_corners):
            # Draw corner point
            cv2.circle(self.display_frame, (x, y), 8, (0, 255, 0), -1)
            cv2.circle(self.display_frame, (x, y), 10, (255, 255, 255), 2)
            
            # Draw corner number
            cv2.putText(
                self.display_frame,
                str(i + 1),
                (x + 15, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )
        
        # Draw lines connecting corners
        if len(self.current_corners) > 1:
            for i in range(len(self.current_corners)):
                j = (i + 1) % len(self.current_corners)
                if j < len(self.current_corners):
                    cv2.line(
                        self.display_frame,
                        self.current_corners[i],
                        self.current_corners[j],
                        (0, 255, 0),
                        2
                    )
        
        # Draw instruction text
        instructions = self.CORNER_INSTRUCTIONS[self.current_stage]
        current_instruction = instructions[len(self.current_corners)] if len(self.current_corners) < 4 else "Press ENTER to confirm"
        
        # Dark background for text
        overlay = self.display_frame.copy()
        cv2.rectangle(overlay, (10, 10), (850, 120), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, self.display_frame, 0.3, 0, self.display_frame)
        
        # Stage title
        stage_name = {
            'full': 'FULL FIELD VIEW',
            'left': 'LEFT SIDE VIEW',
            'right': 'RIGHT SIDE VIEW'
        }[self.current_stage]
        
        cv2.putText(
            self.display_frame,
            f"Calibrating: {stage_name} ({len(self.current_corners)}/4 corners)",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2
        )
        
        # Current instruction
        cv2.putText(
            self.display_frame,
            current_instruction,
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 255),
            2
        )
        
        # Controls
        cv2.putText(
            self.display_frame,
            "ESC: Cancel | ENTER: Confirm view | U: Undo last corner",
            (20, 105),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (200, 200, 200),
            1
        )
    
    def _save_current_corners(self):
        """Save current corners to storage."""
        corner_key = f"{self.current_stage}framecorners"
        self.all_corners[corner_key] = [list(corner) for corner in self.current_corners]
        logger.info(f"Saved {self.current_stage} corners: {self.all_corners[corner_key]}")
    
    def _save_configuration(self):
        """Save complete corner configuration to file."""
        events_dir = get_data_path("events")
        events_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = events_dir / f"{self.event_key}.json"
        
        # Check if file exists
        if output_file.exists():
            logger.warning(f"Configuration file already exists: {output_file}")
            backup_file = events_dir / f"{self.event_key}_backup.json"
            import shutil
            shutil.copy(output_file, backup_file)
            logger.info(f"Created backup at: {backup_file}")
        
        # Save configuration
        with open(output_file, 'w') as f:
            json.dump(self.all_corners, f, indent=4)
        
        logger.info(f"✓ Corner configuration saved to: {output_file}")
        logger.info(f"✓ Event '{self.event_key}' is now calibrated!")
        
        # Display summary
        print("\n" + "="*60)
        print(f"Corner Calibration Complete for {self.event_key}")
        print("="*60)
        print(f"Configuration saved to: {output_file}")
        print("\nCorners defined:")
        print(f"  - Full field: {len(self.all_corners['fullframecorners'])} corners")
        print(f"  - Left side:  {len(self.all_corners['leftframecorners'])} corners")
        print(f"  - Right side: {len(self.all_corners['rightframecorners'])} corners")
        print("\nYou can now run detections with perspective transform:")
        print(f"  python cli.py --detections --live --key {self.match_key}")
        print("="*60 + "\n")

