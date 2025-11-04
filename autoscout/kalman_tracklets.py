"""
Kalman Filter Tracklet Generation Module

Uses Kalman filtering for more sophisticated robot tracking with velocity prediction.
Provides smoother trajectories and better handling of occlusions.
"""

import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import json
import cv2
import numpy as np

from .utils import get_data_path, get_match_video_path
from .perspective import PerspectiveTransformer


logger = logging.getLogger(__name__)


class KalmanTracklet:
    """Represents a single robot tracklet with Kalman filter."""
    
    def __init__(self, tracklet_id: int, detection: Dict, frame_idx: int, field_point: tuple):
        """
        Initialize tracklet with first detection and Kalman filter.
        
        Args:
            tracklet_id: Unique tracklet identifier
            detection: First detection dictionary
            frame_idx: Frame number of first detection
            field_point: Transformed field coordinates
        """
        self.tracklet_id = tracklet_id
        self.color_class = detection['class']  # 'blue' or 'red'
        self.view_type = detection.get('view_type', 'top')  # 'top' or 'side'
        self.detections = [detection]
        self.frames = [frame_idx]
        self.last_seen_frame = frame_idx
        self.is_active = True
        self.missed_frames = 0
        
        # Store field positions
        self.field_positions = [field_point]
        # Initialize Kalman filter
        self._init_kalman_filter(field_point)
    
    def _init_kalman_filter(self, initial_position: List[float]):
        """
        Initialize Kalman filter for position and velocity tracking.
        
        State vector: [x, y, vx, vy]
        Measurement: [x, y]
        """
        self.kalman = cv2.KalmanFilter(4, 2)  # 4 state variables, 2 measurements
        
        # State transition matrix (constant velocity model)
        # x_new = x + vx
        # y_new = y + vy
        # vx_new = vx
        # vy_new = vy
        self.kalman.transitionMatrix = np.array([
            [1, 0, 1, 0],
            [0, 1, 0, 1],
            [0, 0, 1, 0],
            [0, 0, 0, 1]
        ], dtype=np.float32)
        
        # Measurement matrix (we only measure position)
        self.kalman.measurementMatrix = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0]
        ], dtype=np.float32)
        
        # Process noise covariance
        self.kalman.processNoiseCov = np.eye(4, dtype=np.float32) * 0.03
        
        # Measurement noise covariance
        self.kalman.measurementNoiseCov = np.eye(2, dtype=np.float32) * 10
        
        # Error covariance
        self.kalman.errorCovPost = np.eye(4, dtype=np.float32)
        
        # Initial state
        self.kalman.statePost = np.array([
            [initial_position[0]],
            [initial_position[1]],
            [0],  # initial vx
            [0]   # initial vy
        ], dtype=np.float32)
    
    def predict(self) -> Tuple[float, float]:
        """
        Predict next position using Kalman filter.
        
        Returns:
            Predicted (x, y) position
        """
        if self.kalman is None:
            return self.field_positions[-1] if self.field_positions else (0, 0)
        
        prediction = self.kalman.predict()
        return (float(prediction[0]), float(prediction[1]))
    
    def update(self, detection: Dict, frame_idx: int, field_point: tuple):
        """Update tracklet with new detection."""
        self.detections.append(detection)
        self.frames.append(frame_idx)
        self.last_seen_frame = frame_idx
        self.is_active = True
        self.missed_frames = 0
        
        # Update Kalman filter with measurement
        if self.kalman is not None:
            measurement = np.array([
                [field_point[0]],
                [field_point[1]]
            ], dtype=np.float32)
            self.kalman.correct(measurement)
            
            # Store corrected position
            corrected_state = self.kalman.statePost
            corrected_pos = (float(corrected_state[0]), float(corrected_state[1]))
            self.field_positions.append(corrected_pos)
        else:
            self.field_positions.append(field_point)
    
    def miss_detection(self, frame_idx: int):
        """Handle missed detection using Kalman prediction."""
        self.missed_frames += 1
        
        if self.kalman is not None and self.missed_frames <= 3:
            # Use Kalman prediction for missing frame
            predicted_pos = self.predict()
            self.field_positions.append(predicted_pos)
            self.frames.append(frame_idx)
            # Note: we don't add to detections since it's a prediction
    
    def check_timeout(self, current_frame: int, timeout: int = 3):
        """Check if tracklet has timed out."""
        if current_frame - self.last_seen_frame > timeout:
            self.is_active = False
    
    def to_dict(self) -> Dict:
        """Convert tracklet to dictionary for JSON serialization."""
        return {
            'tracklet_id': self.tracklet_id,
            'color_class': self.color_class,
            'view_type': self.view_type,
            'frames': self.frames,
            'num_detections': len(self.detections),
            'first_frame': self.frames[0] if self.frames else None,
            'last_frame': self.frames[-1] if self.frames else None,
            'field_positions': [list(pos) for pos in self.field_positions],
            'detections': self.detections,
            'tracking_method': 'kalman'
        }


class KalmanTrackletGenerator:
    """Generates tracklets using Kalman filtering."""
    
    # Tracklet parameters
    ASSOCIATION_THRESHOLD = 50  # pixels (larger than simple distance matching)
    TIMEOUT_FRAMES = 4  # frames before tracklet is considered inactive
    
    def __init__(
        self,
        match_key: str,
        show_live: bool = False,
        save_video: bool = False,
        force: bool = False
    ):
        """
        Initialize Kalman tracklet generator.
        
        Args:
            match_key: Match identifier
            show_live: Show live progress window
            save_video: Save output video with tracklet visualization
            force: Force reprocessing even if outputs exist
        """
        self.match_key = match_key
        self.show_live = show_live
        self.save_video = save_video
        self.force = force
        
        self.detections_dir = get_data_path("detections") / match_key
        self.tracklets_dir = get_data_path("tracklets") / match_key
        self.tracklets_dir.mkdir(parents=True, exist_ok=True)
        
        self.detections_file = self.detections_dir / "detections.json"
        self.tracklets_file = self.tracklets_dir / "kalman_tracklets.json"
        self.output_video = self.tracklets_dir / f"{match_key}_kalman_tracklets.mp4"
        
        # Extract event key and load perspective transformer
        self.event_key = match_key.rsplit('_', 1)[0]
        try:
            self.perspective = PerspectiveTransformer(self.event_key)
            logger.info(f"Perspective transformer loaded for event: {self.event_key}")
        except FileNotFoundError as e:
            logger.warning(f"Perspective transform not available: {e}")
            self.perspective = None
        
        # Tracklet storage
        self.tracklets: List[KalmanTracklet] = []
        self.next_tracklet_id = 0
        
        # Color definitions
        self.active_colors = {
            'blue': (255, 100, 100),  # Bright blue (BGR)
            'red': (100, 100, 255)     # Bright red (BGR)
        }
        self.inactive_colors = {
            'blue': (150, 50, 50),    # Muted blue (BGR)
            'red': (50, 50, 150)       # Muted red (BGR)
        }
    
    def generate_tracklets(self) -> List[Dict]:
        """
        Generate tracklets from detections using Kalman filtering.
        
        Returns:
            List of tracklet dictionaries
        """
        # Check if detections exist
        if not self.detections_file.exists():
            raise FileNotFoundError(
                f"Detections not found: {self.detections_file}\n"
                f"Run --detections first to generate detections."
            )
        
        # Check if tracklets already exist
        if self.tracklets_file.exists() and not self.force:
            logger.info(f"Kalman tracklets already exist at {self.tracklets_file}")
            logger.info("Use --force to reprocess")
            with open(self.tracklets_file, 'r') as f:
                return json.load(f)
        
        # Load detections
        with open(self.detections_file, 'r') as f:
            frame_detections = json.load(f)
        
        logger.info(f"Loaded {len(frame_detections)} frames of detections")
        
        # Check if field coordinates are available
        if not self.perspective:
            raise RuntimeError(
                "Perspective transform required for tracklet generation.\n"
                f"Run --corners first to calibrate event: {self.event_key}"
            )
        
        # Process tracklets
        self._process_tracklets(frame_detections)
        
        # Convert tracklets to dict format
        tracklet_list = [t.to_dict() for t in self.tracklets]
        
        # Save tracklets
        with open(self.tracklets_file, 'w') as f:
            json.dump(tracklet_list, f, indent=2)
        
        logger.info(f"Kalman tracklets saved to {self.tracklets_file}")
        logger.info(f"Total tracklets generated: {len(tracklet_list)}")
        
        # Generate video if requested
        if self.save_video or self.show_live:
            self._generate_visualization(frame_detections)
        
        return tracklet_list
    
    def _transform_detection_to_field(self, detection: Dict) -> tuple:
        """
        Transform detection bounding box to field coordinates using bottom-center point.
        
        Args:
            detection: Detection dictionary with bbox
            
        Returns:
            (x, y) field coordinates
        """
        bbox = detection['bbox']
        
        # Use bottom-center of bounding box
        bottom_center_x = (bbox[0] + bbox[2]) / 2
        bottom_center_y = bbox[3]  # Bottom of bbox
        
        # Determine which camera and apply appropriate transform
        # Use center to determine camera (for view detection)
        center = detection.get('center', [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2])
        center_x = center[0]
        center_y = center[1]
        
        # Create point array
        point = np.array([[bottom_center_x, bottom_center_y]], dtype="float32")
        
        # Determine camera and transform
        if center_y < self.perspective.TOP_VIEW_Y_THRESHOLD:
            # Top full-field camera
            matrix = self.perspective.full_matrix
            view_type = "top"
        else:
            # Side views
            if center_x < self.perspective.LEFT_RIGHT_X_THRESHOLD:
                # Left camera
                matrix = self.perspective.left_matrix
                view_type = "side"
            else:
                # Right camera
                matrix = self.perspective.right_matrix
                view_type = "side"
        
        # Apply perspective transform
        transformed_point = cv2.perspectiveTransform(point[None, :, :], matrix)[0][0]
        
        return (float(transformed_point[0]), float(transformed_point[1])), view_type
    
    def _process_tracklets(self, frame_detections: List[Dict]):
        """
        Process detections into tracklets using Kalman filtering.
        
        Args:
            frame_detections: List of frame detection dictionaries
        """
        logger.info(f"Processing Kalman tracklets with association threshold: {self.ASSOCIATION_THRESHOLD} pixels")
        logger.info("Using bottom-center of bounding boxes for perspective transform")
        
        for frame_data in frame_detections:
            frame_idx = frame_data['frame']
            detections = frame_data['detections']
            
            # Predict all active tracklets to current frame
            for tracklet in self.tracklets:
                if tracklet.is_active:
                    tracklet.predict()
            
            # Create list of unmatched detections with field points
            unmatched_detections = []
            
            # Match detections to tracklets using Hungarian algorithm (greedy approximation)
            for detection in detections:
                # Skip detections without bbox
                if 'bbox' not in detection:
                    continue
                
                # Transform detection to field coordinates
                field_point, view_type = self._transform_detection_to_field(detection)
                
                # Update detection with view_type
                detection['view_type'] = view_type
                
                color_class = detection['class']
                
                # Find closest active tracklet of same color AND view type
                best_tracklet = None
                best_distance = float('inf')
                
                for tracklet in self.tracklets:
                    if not tracklet.is_active:
                        continue
                    if tracklet.color_class != color_class:
                        continue
                    if tracklet.view_type != view_type:
                        continue
                    
                    # Calculate distance to predicted position
                    predicted_pos = tracklet.predict()
                    distance = np.sqrt(
                        (field_point[0] - predicted_pos[0])**2 + 
                        (field_point[1] - predicted_pos[1])**2
                    )
                    
                    if distance < best_distance and distance <= self.ASSOCIATION_THRESHOLD:
                        best_distance = distance
                        best_tracklet = tracklet
                
                # Update tracklet or mark as unmatched
                if best_tracklet:
                    best_tracklet.update(detection, frame_idx, field_point)
                else:
                    unmatched_detections.append((detection, field_point))
            
            # Create new tracklets for unmatched detections
            for detection, field_point in unmatched_detections:
                new_tracklet = KalmanTracklet(self.next_tracklet_id, detection, frame_idx, field_point)
                self.tracklets.append(new_tracklet)
                self.next_tracklet_id += 1
            
            # Check for timeouts and handle missed detections
            for tracklet in self.tracklets:
                if tracklet.is_active and tracklet.last_seen_frame < frame_idx:
                    tracklet.miss_detection(frame_idx)
                tracklet.check_timeout(frame_idx, self.TIMEOUT_FRAMES)
            
            # Progress update every 30 frames
            if frame_idx % 30 == 0:
                active_count = sum(1 for t in self.tracklets if t.is_active)
                total_count = len(self.tracklets)
                logger.info(f"Frame {frame_idx}: {active_count} active tracklets, {total_count} total")
        
        logger.info(f"Kalman tracklet processing complete. Total tracklets: {len(self.tracklets)}")
    
    def _generate_visualization(self, frame_detections: List[Dict]):
        """
        Generate visualization with Kalman tracklets on split-screen.
        
        Args:
            frame_detections: List of frame detection dictionaries
        """
        # Load match video
        video_path = get_match_video_path(self.match_key)
        if not video_path.exists():
            logger.warning(f"Match video not found: {video_path}")
            return
        
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Could not open video: {video_path}")
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        logger.info(f"Video: {width}x{height} @ {fps:.2f} fps")
        
        # Setup video writer if needed
        video_writer = None
        if self.save_video:
            field_img = self.perspective.get_field_image_copy()
            field_height, field_width = field_img.shape[:2]
            scale = width / field_width
            scaled_field_height = int(field_height * scale)
            output_height = height + scaled_field_height
            
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            video_writer = cv2.VideoWriter(
                str(self.output_video),
                fourcc,
                fps,
                (width, output_height)
            )
            logger.info(f"Will save output video to {self.output_video}")
        
        # Setup live window if needed
        if self.show_live:
            window_name = 'AutoScout - Kalman Tracklets'
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(window_name, 1280, 720)
        
        # Process each frame
        frame_idx = 0
        frame_data_dict = {fd['frame']: fd for fd in frame_detections}
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Check if we have tracklet data for this frame
                if frame_idx in frame_data_dict:
                    # Create split-screen visualization
                    split_screen = self._create_tracklet_visualization(
                        frame, frame_idx, frame_data_dict[frame_idx]
                    )
                    
                    if self.show_live:
                        cv2.imshow(window_name, split_screen)
                        key = cv2.waitKey(1) & 0xFF
                        if key == 27:  # ESC
                            logger.info("User interrupted visualization (ESC pressed)")
                            break
                    
                    if self.save_video:
                        video_writer.write(split_screen)
                
                frame_idx += 1
        
        finally:
            cap.release()
            if video_writer:
                video_writer.release()
                logger.info(f"Output video saved to {self.output_video}")
            if self.show_live:
                cv2.destroyAllWindows()
    
    def _create_tracklet_visualization(
        self, 
        video_frame: np.ndarray,
        frame_idx: int,
        frame_data: Dict
    ) -> np.ndarray:
        """
        Create split-screen visualization with Kalman tracklets.
        
        Args:
            video_frame: Video frame
            frame_idx: Current frame index
            frame_data: Detection data for this frame
            
        Returns:
            Combined split-screen image
        """
        # Get fresh field image
        field_img = self.perspective.get_field_image_copy()
        
        # Draw corner points
        self.perspective.draw_corners_on_field(field_img)
        
        # Draw all tracklets
        for tracklet in self.tracklets:
            # Skip tracklets that haven't started yet
            if tracklet.frames[0] > frame_idx:
                continue
            
            # Determine if tracklet is active at this frame
            is_active = tracklet.last_seen_frame >= frame_idx - self.TIMEOUT_FRAMES
            
            # Choose color based on active/inactive status
            if is_active:
                color = self.active_colors[tracklet.color_class]
            else:
                color = self.inactive_colors[tracklet.color_class]
            
            # Draw tracklet path
            self._draw_tracklet_on_field(field_img, tracklet, frame_idx, color, is_active)
        
        # Scale field to match video width
        video_height, video_width = video_frame.shape[:2]
        field_height, field_width = field_img.shape[:2]
        
        scale = video_width / field_width
        scaled_field_width = video_width
        scaled_field_height = int(field_height * scale)
        
        field_resized = cv2.resize(
            field_img,
            (scaled_field_width, scaled_field_height),
            interpolation=cv2.INTER_LINEAR
        )
        
        # Add info overlay
        self._add_tracklet_info(field_resized, frame_idx)
        
        # Combine video and field vertically
        split_screen = np.vstack([video_frame, field_resized])
        
        return split_screen
    
    def _draw_tracklet_on_field(
        self,
        field_img: np.ndarray,
        tracklet: KalmanTracklet,
        current_frame: int,
        color: Tuple[int, int, int],
        is_active: bool
    ):
        """
        Draw a single Kalman tracklet on the field image.
        
        Args:
            field_img: Field image to draw on
            tracklet: Tracklet to draw
            current_frame: Current frame index
            color: BGR color tuple
            is_active: Whether tracklet is currently active
        """
        # Get positions up to current frame
        positions_to_draw = []
        for i, frame in enumerate(tracklet.frames):
            if frame <= current_frame and i < len(tracklet.field_positions):
                positions_to_draw.append(tracklet.field_positions[i])
        
        if len(positions_to_draw) < 1:
            return
        
        # Draw path lines (Kalman-smoothed trajectory)
        if len(positions_to_draw) >= 2:
            for i in range(len(positions_to_draw) - 1):
                pt1 = (int(positions_to_draw[i][0]), int(positions_to_draw[i][1]))
                pt2 = (int(positions_to_draw[i+1][0]), int(positions_to_draw[i+1][1]))
                
                # Thicker line for active tracklets
                thickness = 3 if is_active else 2
                cv2.line(field_img, pt1, pt2, color, thickness)
        
        # Draw current position based on view type
        last_pos = positions_to_draw[-1]
        x, y = int(last_pos[0]), int(last_pos[1])
        
        if tracklet.view_type == "top":
            # Square for full-field camera tracklets
            size = 10 if is_active else 6
            cv2.rectangle(field_img, (x - size, y - size), (x + size, y + size), color, -1)
            cv2.rectangle(field_img, (x - size, y - size), (x + size, y + size), (255, 255, 255), 2)
        else:
            # Circle for side-view camera tracklets
            radius = 10 if is_active else 6
            cv2.circle(field_img, (x, y), radius, color, -1)
            cv2.circle(field_img, (x, y), radius + 1, (255, 255, 255), 2)
        
        # Draw tracklet ID near current position
        if is_active:
            cv2.putText(
                field_img,
                f"K{tracklet.tracklet_id}",  # K prefix for Kalman
                (x + 15, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )
    
    def _add_tracklet_info(self, field_img: np.ndarray, frame_idx: int):
        """Add information overlay to field image."""
        # Count active tracklets
        active_count = sum(
            1 for t in self.tracklets 
            if t.last_seen_frame >= frame_idx - self.TIMEOUT_FRAMES
        )
        
        # Dark background for text
        overlay = field_img.copy()
        cv2.rectangle(overlay, (10, 10), (550, 80), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, field_img, 0.3, 0, field_img)
        
        # Title
        cv2.putText(
            field_img,
            "Kalman Tracklets - Top-Down Field View",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
        
        # Stats
        cv2.putText(
            field_img,
            f"Frame: {frame_idx} | Active: {active_count} | Total: {len(self.tracklets)}",
            (20, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (200, 200, 200),
            1
        )

