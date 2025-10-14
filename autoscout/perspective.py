"""
Perspective Transform Module

Handles perspective transformations from match video camera angles
to top-down field view coordinates.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Tuple, Optional
import numpy as np
import cv2

from .utils import get_data_path


logger = logging.getLogger(__name__)


class PerspectiveTransformer:
    """Manages perspective transformations for multiple camera views."""
    
    # Camera view boundaries (y-coordinate threshold for top/bottom split)
    TOP_VIEW_Y_THRESHOLD = 644
    # Camera view boundaries (x-coordinate threshold for left/right split)
    LEFT_RIGHT_X_THRESHOLD = 959
    
    def __init__(self, event_key: str):
        """
        Initialize perspective transformer.
        
        Args:
            event_key: Event key (e.g., '2025cave')
        """
        self.event_key = event_key
        
        # Load event and field corners
        event_corners = self._load_event_corners()
        field_corners = self._load_field_corners()
        
        # Store corners for visualization
        self.video_corners = {
            'full': event_corners['fullframecorners'],
            'left': event_corners['leftframecorners'],
            'right': event_corners['rightframecorners']
        }
        
        self.field_corners = {
            'full': field_corners['fullfieldcorners'],
            'left': field_corners['leftfieldcorners'],
            'right': field_corners['rightfieldcorners']
        }
        
        # Create perspective transform matrices
        self.full_matrix = self._create_transform_matrix(
            event_corners['fullframecorners'],
            field_corners['fullfieldcorners']
        )
        
        self.left_matrix = self._create_transform_matrix(
            event_corners['leftframecorners'],
            field_corners['leftfieldcorners']
        )
        
        self.right_matrix = self._create_transform_matrix(
            event_corners['rightframecorners'],
            field_corners['rightfieldcorners']
        )
        
        # Load top-down field image
        self.field_image = self._load_field_image()
        
        logger.info("Perspective transformers initialized for event: {}".format(event_key))
    
    def _load_event_corners(self) -> Dict:
        """Load event-specific corner coordinates for match video."""
        corners_file = get_data_path("events") / f"{self.event_key}.json"
        
        if not corners_file.exists():
            raise FileNotFoundError(
                f"Event corners file not found: {corners_file}\n"
                f"Please create corner definitions for event: {self.event_key}"
            )
        
        with open(corners_file, 'r') as f:
            return json.load(f)
    
    def _load_field_corners(self) -> Dict:
        """Load field corner coordinates for top-down view."""
        corners_file = get_data_path("events") / "fieldcorners.json"
        
        if not corners_file.exists():
            raise FileNotFoundError(
                f"Field corners file not found: {corners_file}"
            )
        
        with open(corners_file, 'r') as f:
            return json.load(f)
    
    def _load_field_image(self) -> np.ndarray:
        """Load top-down field image."""
        from .utils import PROJECT_ROOT
        field_image_path = PROJECT_ROOT / "assets" / "field_top_down.png"
        
        if not field_image_path.exists():
            raise FileNotFoundError(
                f"Field image not found: {field_image_path}"
            )
        
        image = cv2.imread(str(field_image_path))
        if image is None:
            raise RuntimeError(f"Failed to load field image from {field_image_path}")
        
        return image
    
    def _create_transform_matrix(
        self,
        src_corners: list,
        dst_corners: list
    ) -> np.ndarray:
        """
        Create perspective transform matrix.
        
        Args:
            src_corners: Source coordinates (from video)
            dst_corners: Destination coordinates (on field)
            
        Returns:
            3x3 perspective transform matrix
        """
        src = np.array(src_corners, dtype="float32")
        dst = np.array(dst_corners, dtype="float32")
        
        matrix = cv2.getPerspectiveTransform(src, dst)
        return matrix
    
    def transform_point(
        self,
        point: Tuple[float, float]
    ) -> Tuple[Tuple[int, int], str]:
        """
        Transform a point from video coordinates to field coordinates.
        
        Args:
            point: (x, y) coordinates in video frame
            
        Returns:
            Tuple of ((x, y) field coordinates, view_type)
            view_type is 'top' for full field, 'side' for side views
        """
        x, y = point
        point_array = np.array([[point]], dtype="float32")
        
        # Determine which camera view based on position
        if y < self.TOP_VIEW_Y_THRESHOLD:
            # Full field camera (top view)
            transformed = cv2.perspectiveTransform(point_array, self.full_matrix)[0][0]
            view_type = 'top'
        else:
            # Bottom views (left or right side cameras)
            if x < self.LEFT_RIGHT_X_THRESHOLD:
                # Left side camera
                transformed = cv2.perspectiveTransform(point_array, self.left_matrix)[0][0]
            else:
                # Right side camera
                transformed = cv2.perspectiveTransform(point_array, self.right_matrix)[0][0]
            view_type = 'side'
        
        return (int(transformed[0]), int(transformed[1])), view_type
    
    def get_field_image_copy(self) -> np.ndarray:
        """Get a copy of the field image for drawing."""
        return self.field_image.copy()
    
    def draw_detection_on_field(
        self,
        field_image: np.ndarray,
        field_point: Tuple[int, int],
        view_type: str,
        color: Tuple[int, int, int],
        confidence: float
    ):
        """
        Draw a detection on the field image.
        
        Args:
            field_image: Field image to draw on
            field_point: (x, y) coordinates on field
            view_type: 'top' for square, 'side' for circle
            color: BGR color tuple
            confidence: Detection confidence (0-1)
        """
        x, y = field_point
        
        # Check if point is within field bounds
        h, w = field_image.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            return
        
        # Draw based on view type
        if view_type == 'top':
            # Square for top view detections
            size = 8
            cv2.rectangle(
                field_image,
                (x - size, y - size),
                (x + size, y + size),
                color,
                -1  # Filled
            )
            # Add border
            cv2.rectangle(
                field_image,
                (x - size, y - size),
                (x + size, y + size),
                (255, 255, 255),
                1
            )
        else:
            # Circle for side view detections
            radius = 10
            cv2.circle(
                field_image,
                (x, y),
                radius,
                color,
                -1  # Filled
            )
            # Add border
            cv2.circle(
                field_image,
                (x, y),
                radius,
                (255, 255, 255),
                1
            )
    
    def draw_corners_on_frame(self, frame: np.ndarray):
        """
        Draw corner points on video frame.
        
        Args:
            frame: Video frame to draw on
        """
        corner_color = (128, 0, 128)  # Purple
        corner_radius = 5
        
        # Draw all corner sets
        for corner_set in self.video_corners.values():
            for corner in corner_set:
                x, y = corner
                cv2.circle(frame, (int(x), int(y)), corner_radius, corner_color, -1)
                cv2.circle(frame, (int(x), int(y)), corner_radius + 1, (255, 255, 255), 1)
    
    def draw_corners_on_field(self, field_image: np.ndarray):
        """
        Draw corner points on field image.
        
        Args:
            field_image: Field image to draw on
        """
        corner_color = (128, 0, 128)  # Purple
        corner_radius = 4
        
        # Draw all corner sets
        for corner_set in self.field_corners.values():
            for corner in corner_set:
                x, y = corner
                cv2.circle(field_image, (int(x), int(y)), corner_radius, corner_color, -1)
                cv2.circle(field_image, (int(x), int(y)), corner_radius + 1, (255, 255, 255), 1)
