"""
Robot Detector Module

Handles frame-by-frame robot detection using computer vision models.
Includes optional live visualization and video output.
"""

import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import json
import cv2
import numpy as np
from ultralytics import YOLO

from .utils import get_data_path, get_match_video_path, get_models_path
from .perspective import PerspectiveTransformer


logger = logging.getLogger(__name__)


class RobotDetector:
    """Detects robots in match videos frame-by-frame."""
    
    # Default timing for full match tracking (in seconds)
    DEFAULT_START_TIME = 8.0
    DEFAULT_END_TIME = 140.0
    
    def __init__(
        self,
        match_key: str,
        show_live: bool = False,
        save_video: bool = False,
        force: bool = False,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        duration: Optional[float] = None
    ):
        """
        Initialize robot detector.
        
        Args:
            match_key: Match identifier
            show_live: Show live progress window
            save_video: Save output video with bounding boxes
            force: Force reprocessing even if outputs exist
            start_time: Start time in seconds (default: 8s)
            end_time: End time in seconds (default: 140s)
            duration: Track only this many seconds from start (overrides end_time)
        """
        self.match_key = match_key
        self.show_live = show_live
        self.save_video = save_video
        self.force = force
        
        # Set timing parameters
        self.start_time = start_time if start_time is not None else self.DEFAULT_START_TIME
        if duration is not None:
            self.end_time = self.start_time + duration
        else:
            self.end_time = end_time if end_time is not None else self.DEFAULT_END_TIME
        
        self.video_path = get_match_video_path(match_key)
        self.detections_dir = get_data_path("detections") / match_key
        self.detections_dir.mkdir(parents=True, exist_ok=True)
        
        self.detections_file = self.detections_dir / "detections.json"
        self.output_video = self.detections_dir / f"{match_key}_detections.mp4"
        
        # Load YOLO model
        model_path = get_models_path() / "ventura-best-2.pt"
        if not model_path.exists():
            raise FileNotFoundError(f"YOLO model not found at {model_path}")
        
        logger.info(f"Loading YOLO model from {model_path}")
        self.model = YOLO(str(model_path))
        
        # Class names (blue and red)
        self.class_names = ['blue', 'red']
        self.class_colors = {
            'blue': (255, 0, 0),  # BGR format
            'red': (0, 0, 255)
        }
        
        # Extract event key from match key (e.g., '2025cave_qm1' -> '2025cave')
        self.event_key = match_key.rsplit('_', 1)[0]
        
        # Initialize perspective transformer
        try:
            self.perspective = PerspectiveTransformer(self.event_key)
            logger.info(f"Perspective transformer loaded for event: {self.event_key}")
        except FileNotFoundError as e:
            logger.warning(f"Perspective transform not available: {e}")
            self.perspective = None
        
    def run_detections(self) -> List[Dict]:
        """
        Run robot detection on the match video.
        
        Returns:
            List of detection dictionaries, one per frame
        """
        # Check if video exists
        if not self.video_path.exists():
            raise FileNotFoundError(
                f"Match video not found: {self.video_path}\n"
                f"Run --get-match first to download the video."
            )
        
        # Check if detections already exist
        if self.detections_file.exists() and not self.force:
            logger.info(f"Detections already exist at {self.detections_file}")
            logger.info("Use --force to reprocess")
            with open(self.detections_file, 'r') as f:
                return json.load(f)
        
        logger.info(f"Processing video: {self.video_path}")
        logger.info(f"Tracking from {self.start_time}s to {self.end_time}s")
        
        # Process video
        detections = self._process_video()
        
        # Save detections
        with open(self.detections_file, 'w') as f:
            json.dump(detections, f, indent=2)
        
        logger.info(f"Detections saved to {self.detections_file}")
        logger.info(f"Total frames processed: {len(detections)}")
        logger.info(f"Total detections: {sum(len(d['detections']) for d in detections)}")
        
        return detections
    
    def _process_video(self) -> List[Dict]:
        """
        Process video frame-by-frame and detect robots.
        
        Returns:
            List of frame detections
        """
        # Open video
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Could not open video: {self.video_path}")
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        logger.info(f"Video: {width}x{height} @ {fps:.2f} fps, {total_frames} frames")
        
        # Calculate frame range
        start_frame = int(self.start_time * fps)
        end_frame = int(self.end_time * fps)
        end_frame = min(end_frame, total_frames)
        
        logger.info(f"Processing frames {start_frame} to {end_frame}")
        
        # Setup video writer if needed
        video_writer = None
        if self.save_video:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            
            # Calculate output video size (split-screen if perspective available)
            if self.perspective:
                field_img = self.perspective.get_field_image_copy()
                field_height, field_width = field_img.shape[:2]
                scale = width / field_width
                scaled_field_height = int(field_height * scale)
                output_height = height + scaled_field_height
                output_width = width
            else:
                output_height = height
                output_width = width
            
            video_writer = cv2.VideoWriter(
                str(self.output_video),
                fourcc,
                fps,
                (output_width, output_height)
            )
            logger.info(f"Will save output video to {self.output_video}")
            
            if self.perspective:
                logger.info(f"Output video will include split-screen with field view")
        
        # Setup live window if needed
        if self.show_live:
            window_name = 'AutoScout - Detections & Field View'
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            
            # Calculate split-screen size
            if self.perspective:
                # Split screen: video on top, field on bottom
                field_img = self.perspective.get_field_image_copy()
                field_height, field_width = field_img.shape[:2]
                
                # Scale field to match video width
                scale = width / field_width
                scaled_field_height = int(field_height * scale)
                
                split_screen_height = height + scaled_field_height
                cv2.resizeWindow(window_name, width, split_screen_height)
                
                self.split_screen_info = {
                    'field_scale': scale,
                    'field_height': scaled_field_height,
                    'window_name': window_name
                }
            else:
                # No perspective, just show video
                cv2.resizeWindow(window_name, 1280, 720)
                self.split_screen_info = None
        
        # Seek to start frame
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        
        detections_list = []
        frame_idx = start_frame
        
        try:
            while frame_idx < end_frame:
                ret, frame = cap.read()
                if not ret:
                    break
                
                timestamp = frame_idx / fps
                
                # Run YOLO detection
                results = self.model(frame, verbose=False)[0]
                
                # Parse detections
                frame_detections = []
                for box in results.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    confidence = float(box.conf[0].cpu().numpy())
                    class_id = int(box.cls[0].cpu().numpy())
                    class_name = self.class_names[class_id]
                    
                    # Calculate center point of bounding box
                    center_x = (x1 + x2) / 2
                    # center_y = (y1 + y2) / 2
                    center_y = y2
                    
                    detection_data = {
                        'bbox': [float(x1), float(y1), float(x2), float(y2)],
                        'confidence': confidence,
                        'class': class_name,
                        'class_id': class_id,
                        'center': [float(center_x), float(center_y)]
                    }
                    
                    # Add field coordinates if perspective transform available
                    if self.perspective:
                        field_point, view_type = self.perspective.transform_point(
                            (center_x, center_y)
                        )
                        detection_data['field_point'] = list(field_point)
                        detection_data['view_type'] = view_type
                    
                    frame_detections.append(detection_data)
                
                # Store frame detections
                detections_list.append({
                    'frame': frame_idx,
                    'timestamp': timestamp,
                    'detections': frame_detections
                })
                
                # Draw detections on frame if live or saving video
                if self.show_live or self.save_video:
                    annotated_frame = self._draw_detections(frame.copy(), frame_detections)
                    
                    # Draw corner points if perspective available
                    if self.perspective:
                        self.perspective.draw_corners_on_frame(annotated_frame)
                    
                    # Add timestamp and info text
                    cv2.putText(
                        annotated_frame,
                        f"Frame: {frame_idx} | Time: {timestamp:.2f}s | Detections: {len(frame_detections)}",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (255, 255, 255),
                        2
                    )
                    
                    # Create split-screen if perspective available
                    output_frame = annotated_frame
                    if self.perspective:
                        split_screen_frame = self._create_split_screen(
                            annotated_frame,
                            frame_detections
                        )
                        
                        if self.show_live:
                            cv2.imshow(
                                self.split_screen_info['window_name'] if self.split_screen_info else 'AutoScout Detections',
                                split_screen_frame
                            )
                        
                        # Use split-screen for video output
                        if self.save_video:
                            output_frame = split_screen_frame
                    else:
                        if self.show_live:
                            cv2.imshow('AutoScout Detections', annotated_frame)
                    
                    if self.show_live:
                        # Press ESC to quit early
                        key = cv2.waitKey(1) & 0xFF
                        if key == 27:  # ESC key
                            logger.info("User interrupted processing (ESC pressed)")
                            break
                    
                    if self.save_video:
                        video_writer.write(output_frame)
                
                # Progress update every 30 frames
                if frame_idx % 30 == 0:
                    progress = (frame_idx - start_frame) / (end_frame - start_frame) * 100
                    logger.info(f"Progress: {progress:.1f}% | Frame {frame_idx}/{end_frame} | Detections: {len(frame_detections)}")
                
                frame_idx += 1
        
        finally:
            # Cleanup
            cap.release()
            if video_writer is not None:
                video_writer.release()
                logger.info(f"Output video saved to {self.output_video}")
            if self.show_live:
                cv2.destroyAllWindows()
        
        return detections_list
    
    def _draw_detections(self, frame: np.ndarray, detections: List[Dict]) -> np.ndarray:
        """
        Draw bounding boxes and labels on frame.
        
        Args:
            frame: Input frame
            detections: List of detection dictionaries
            
        Returns:
            Annotated frame
        """
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            confidence = det['confidence']
            class_name = det['class']
            color = self.class_colors[class_name]
            
            # Draw bounding box
            cv2.rectangle(
                frame,
                (int(x1), int(y1)),
                (int(x2), int(y2)),
                color,
                2
            )
            
            # Draw label with confidence
            label = f"{class_name}: {confidence:.2f}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            
            # Draw label background
            cv2.rectangle(
                frame,
                (int(x1), int(y1) - label_size[1] - 10),
                (int(x1) + label_size[0], int(y1)),
                color,
                -1
            )
            
            # Draw label text
            cv2.putText(
                frame,
                label,
                (int(x1), int(y1) - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )
        
        return frame
    
    def _create_split_screen(
        self,
        video_frame: np.ndarray,
        detections: List[Dict]
    ) -> np.ndarray:
        """
        Create split-screen view with video on top and field on bottom.
        
        Args:
            video_frame: Annotated video frame
            detections: List of detections with field coordinates
            
        Returns:
            Combined split-screen image
        """
        # Get fresh field image
        field_img = self.perspective.get_field_image_copy()
        
        # Draw corner points on field
        self.perspective.draw_corners_on_field(field_img)
        
        # Draw all detections on field
        for det in detections:
            if 'field_point' not in det:
                continue
            
            field_point = tuple(det['field_point'])
            view_type = det['view_type']
            color = self.class_colors[det['class']]
            confidence = det['confidence']
            
            self.perspective.draw_detection_on_field(
                field_img,
                field_point,
                view_type,
                color,
                confidence
            )
        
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
        
        # Add legend to field view
        legend_y = 20
        cv2.putText(
            field_resized,
            "Top-Down Field View",
            (10, legend_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
        
        legend_y += 30
        cv2.putText(
            field_resized,
            "Square = Full Field Camera | Circle = Side Camera",
            (10, legend_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1
        )
        
        # Combine video and field vertically
        split_screen = np.vstack([video_frame, field_resized])
        
        return split_screen

