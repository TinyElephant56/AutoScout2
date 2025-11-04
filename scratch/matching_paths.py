"""
Visualization script for Kalman tracklets.
Displays tracklets frame by frame on the field view.
"""

import json
import cv2
import numpy as np
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from autoscout.perspective import PerspectiveTransformer


# Configuration
MATCH_KEY = "2025cave_f1m1"
EVENT_KEY = "2025cave"
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / MATCH_KEY / "kalman_tracklets.json"

# Visualization parameters
TIMEOUT_FRAMES = 3  # Same as tracklets.py
FPS = 30  # Frames per second for visualization

# Color definitions (BGR)
ACTIVE_COLORS = {
    'blue': (255, 100, 100),  # Bright blue
    'red': (100, 100, 255)     # Bright red
}
INACTIVE_COLORS = {
    'blue': (150, 50, 50),    # Muted blue
    'red': (50, 50, 150)       # Muted red
}


def load_tracklets(tracklets_file):
    """Load tracklets from JSON file."""
    with open(tracklets_file, 'r') as f:
        tracklets = json.load(f)
    print(f"Loaded {len(tracklets)} tracklets")
    return tracklets


def get_frame_range(tracklets):
    """Get the min and max frame numbers from tracklets."""
    min_frame = float('inf')
    max_frame = 0
    
    for tracklet in tracklets:
        if tracklet['frames']:
            min_frame = min(min_frame, min(tracklet['frames']))
            max_frame = max(max_frame, max(tracklet['frames']))
    
    return int(min_frame), int(max_frame)


def draw_tracklet_on_field(field_img, tracklet, current_frame):
    """
    Draw a single tracklet on the field image.
    
    Args:
        field_img: Field image to draw on
        tracklet: Tracklet dictionary
        current_frame: Current frame index
    """
    # Check if tracklet has started yet
    if not tracklet['frames'] or tracklet['frames'][0] > current_frame:
        return
    
    # Determine if tracklet is active at this frame
    last_frame = tracklet['frames'][-1] if tracklet['frames'] else 0
    is_active = last_frame >= current_frame - TIMEOUT_FRAMES
    
    # Choose color based on active/inactive status
    color_class = tracklet['color_class']
    if is_active:
        color = ACTIVE_COLORS[color_class]
    else:
        color = INACTIVE_COLORS[color_class]
    
    # Get positions up to current frame
    positions_to_draw = []
    for i, frame in enumerate(tracklet['frames']):
        if frame <= current_frame and i < len(tracklet['field_positions']):
            positions_to_draw.append(tracklet['field_positions'][i])
    
    if len(positions_to_draw) < 1:
        return
    
    # Draw path lines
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
    
    view_type = tracklet.get('view_type', 'top')
    if view_type == "top":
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
            str(tracklet['tracklet_id']),
            (x + 15, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )


def add_info_overlay(field_img, frame_idx, tracklets):
    """Add information overlay to field image."""
    # Count active tracklets at this frame
    active_count = 0
    for tracklet in tracklets:
        if tracklet['frames']:
            last_frame = tracklet['frames'][-1]
            if last_frame >= frame_idx - TIMEOUT_FRAMES and tracklet['frames'][0] <= frame_idx:
                active_count += 1
    
    # Dark background for text
    overlay = field_img.copy()
    cv2.rectangle(overlay, (10, 10), (600, 80), (0, 0, 0), -1)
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
        f"Frame: {frame_idx} | Active: {active_count} | Total: {len(tracklets)}",
        (20, 65),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (200, 200, 200),
        1
    )


def visualize_tracklets():
    """Main visualization function."""
    # Load tracklets
    print(f"Loading tracklets from: {TRACKLETS_FILE}")
    tracklets = load_tracklets(TRACKLETS_FILE)
    
    # Load perspective transformer
    print(f"Loading perspective transformer for event: {EVENT_KEY}")
    perspective = PerspectiveTransformer(EVENT_KEY)
    
    # Get frame range
    min_frame, max_frame = get_frame_range(tracklets)
    print(f"Frame range: {min_frame} to {max_frame} ({max_frame - min_frame + 1} frames)")
    
    # Create window
    window_name = 'Kalman Tracklets Visualization'
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1400, 800)
    
    # Calculate delay for FPS (in milliseconds)
    delay = int(1000 / FPS)
    
    print("\nControls:")
    print("  SPACE - Pause/Resume")
    print("  ESC   - Exit")
    print("  RIGHT - Next frame (when paused)")
    print("  LEFT  - Previous frame (when paused)")
    print("\nStarting visualization...")
    
    paused = False
    current_frame = min_frame
    
    try:
        while current_frame <= max_frame:
            # Get fresh field image
            field_img = perspective.get_field_image_copy()
            
            # Draw corner points
            perspective.draw_corners_on_field(field_img)
            
            # Draw all tracklets
            for tracklet in tracklets:
                draw_tracklet_on_field(field_img, tracklet, current_frame)
            
            # Add info overlay
            add_info_overlay(field_img, current_frame, tracklets)
            
            # Display
            cv2.imshow(window_name, field_img)
            
            # Handle key presses
            if paused:
                key = cv2.waitKey(0) & 0xFF
            else:
                key = cv2.waitKey(delay) & 0xFF
            
            if key == 27:  # ESC
                print("\nExiting visualization (ESC pressed)")
                break
            elif key == ord(' '):  # SPACE
                paused = not paused
                status = "Paused" if paused else "Playing"
                print(f"\n{status} at frame {current_frame}")
            elif key == 83:  # RIGHT arrow
                if paused:
                    current_frame += 1
                    if current_frame > max_frame:
                        current_frame = max_frame
                    continue
            elif key == 81:  # LEFT arrow
                if paused:
                    current_frame -= 1
                    if current_frame < min_frame:
                        current_frame = min_frame
                    continue
            
            if not paused:
                current_frame += 1
    
    finally:
        cv2.destroyAllWindows()
        print("\nVisualization complete!")


if __name__ == "__main__":
    visualize_tracklets()

