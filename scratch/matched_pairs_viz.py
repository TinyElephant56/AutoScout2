"""
Visualization script for matched tracklet pairs.
Displays tracklets frame by frame on the field view, with matched pairs highlighted in yellow.
Outputs an MP4 video file and optionally displays a live window.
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
OUTPUT_VIDEO = Path(__file__).parent.parent / "data" / "tracklets" / MATCH_KEY / "matched_pairs_visualization.mp4"
SHOW_WINDOW = True  # Set to False to only write video without showing window
TYPICAL_OFFSET_PIXELS = 100
EPSILON = 1e-6

# Scoring weights (from weight_tuning.py)
WEIGHT_MOVEMENT = 0.20
WEIGHT_CONSISTENCY = 0.35
WEIGHT_DISTANCE = 0.20
WEIGHT_DIRECTION = 0.25

# Temporal overlap scaling
MAX_OVERLAP_FRAMES = 30

# Minimum overlap frames to consider
MIN_OVERLAP_FRAMES = 5

# Number of top pairs to highlight
TOP_N = 40

# Visualization parameters
TIMEOUT_FRAMES = 3
FPS = 30

# Color definitions (BGR)
# Yellow for matched pairs
MATCHED_COLOR = (0, 255, 255)  # Bright yellow
MATCHED_COLOR_INACTIVE = (0, 150, 150)  # Muted yellow

# Normal colors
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


def find_temporal_overlap(tracklet_a, tracklet_b):
    """Find overlapping frames between two tracklets."""
    frames_a = tracklet_a['frames']
    frames_b = tracklet_b['frames']
    
    overlap_data = []
    for i, frame_a in enumerate(frames_a):
        if frame_a in frames_b:
            j = frames_b.index(frame_a)
            overlap_data.append({
                'frame': frame_a,
                'idx_a': i,
                'idx_b': j
            })
    
    return overlap_data


def calculate_path_length(positions):
    """Calculate total path length from a sequence of positions."""
    if len(positions) < 2:
        return 0.0
    
    total_length = 0.0
    for i in range(len(positions) - 1):
        p1 = np.array(positions[i])
        p2 = np.array(positions[i + 1])
        distance = np.linalg.norm(p2 - p1)
        total_length += distance
    
    return total_length


def calculate_movement_score(tracklet_a, tracklet_b, overlap_data):
    """Calculate Movement/Overlap Strength."""
    if not overlap_data:
        return 0.0
    
    positions_a = [tracklet_a['field_positions'][item['idx_a']] for item in overlap_data]
    positions_b = [tracklet_b['field_positions'][item['idx_b']] for item in overlap_data]
    
    L_A = calculate_path_length(positions_a)
    L_B = calculate_path_length(positions_b)
    
    if max(L_A, L_B) < EPSILON:
        return 0.0
    
    return min(L_A, L_B) / (max(L_A, L_B) + EPSILON)


def calculate_alignment_scores(tracklet_a, tracklet_b, overlap_data):
    """Calculate Consistency and Distance scores."""
    if not overlap_data:
        return 0.0, 0.0
    
    distances = []
    for item in overlap_data:
        pos_a = np.array(tracklet_a['field_positions'][item['idx_a']])
        pos_b = np.array(tracklet_b['field_positions'][item['idx_b']])
        distance = np.linalg.norm(pos_a - pos_b)
        distances.append(distance)
    
    distances = np.array(distances)
    median_offset = np.median(distances)
    std_offset = np.std(distances)
    
    consistency_ratio = std_offset / (median_offset + EPSILON)
    consistency_score = np.exp(-3.0 * consistency_ratio)
    
    normalized_median = median_offset / TYPICAL_OFFSET_PIXELS
    distance_score = np.exp(-0.8 * normalized_median)
    
    return consistency_score, distance_score


def calculate_direction_score(tracklet_a, tracklet_b, overlap_data):
    """Calculate Direction Alignment score."""
    if len(overlap_data) < 2:
        return 0.5
    
    cosine_similarities = []
    
    for i in range(len(overlap_data) - 1):
        pos_a_curr = np.array(tracklet_a['field_positions'][overlap_data[i]['idx_a']])
        pos_a_next = np.array(tracklet_a['field_positions'][overlap_data[i+1]['idx_a']])
        
        pos_b_curr = np.array(tracklet_b['field_positions'][overlap_data[i]['idx_b']])
        pos_b_next = np.array(tracklet_b['field_positions'][overlap_data[i+1]['idx_b']])
        
        v_a = pos_a_next - pos_a_curr
        v_b = pos_b_next - pos_b_curr
        
        mag_a = np.linalg.norm(v_a)
        mag_b = np.linalg.norm(v_b)
        
        if mag_a < 1e-6 or mag_b < 1e-6:
            continue
        
        dot_product = np.dot(v_a, v_b)
        cosine = dot_product / (mag_a * mag_b)
        cosine = np.clip(cosine, -1.0, 1.0)
        
        cosine_similarities.append(cosine)
    
    if len(cosine_similarities) == 0:
        return 0.5
    
    mean_cosine = np.mean(cosine_similarities)
    return (mean_cosine + 1.0) / 2.0


def evaluate_pair(tracklet_a, tracklet_b):
    """Evaluate a tracklet pair and return combined score."""
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if len(overlap_data) < MIN_OVERLAP_FRAMES:
        return None
    
    movement_score = calculate_movement_score(tracklet_a, tracklet_b, overlap_data)
    consistency_score, distance_score = calculate_alignment_scores(tracklet_a, tracklet_b, overlap_data)
    direction_score = calculate_direction_score(tracklet_a, tracklet_b, overlap_data)
    
    base_combined_score = (
        WEIGHT_MOVEMENT * movement_score +
        WEIGHT_CONSISTENCY * consistency_score +
        WEIGHT_DISTANCE * distance_score +
        WEIGHT_DIRECTION * direction_score
    )
    
    num_overlap = len(overlap_data)
    temporal_factor = min(num_overlap / MAX_OVERLAP_FRAMES, 1.0)
    final_combined_score = base_combined_score * temporal_factor
    
    return final_combined_score


def find_top_pairs(tracklets, top_n=TOP_N):
    """Find the top N tracklet pairs."""
    print(f"Searching for top {top_n} tracklet pairs...")
    
    # Separate tracklets by view type
    top_tracklets = [t for t in tracklets if t['view_type'] == 'top']
    side_tracklets = [t for t in tracklets if t['view_type'] == 'side']
    
    # Separate by color
    top_blue = [t for t in top_tracklets if t['color_class'] == 'blue']
    top_red = [t for t in top_tracklets if t['color_class'] == 'red']
    side_blue = [t for t in side_tracklets if t['color_class'] == 'blue']
    side_red = [t for t in side_tracklets if t['color_class'] == 'red']
    
    results = []
    
    # Blue pairs
    for top_t in top_blue:
        for side_t in side_blue:
            score = evaluate_pair(top_t, side_t)
            if score is not None:
                results.append({
                    'pair': (top_t['tracklet_id'], side_t['tracklet_id']),
                    'score': score
                })
    
    # Red pairs
    for top_t in top_red:
        for side_t in side_red:
            score = evaluate_pair(top_t, side_t)
            if score is not None:
                results.append({
                    'pair': (top_t['tracklet_id'], side_t['tracklet_id']),
                    'score': score
                })
    
    # Sort by score and get top N
    results.sort(key=lambda x: x['score'], reverse=True)
    top_pairs = [r['pair'] for r in results[:top_n]]
    
    print(f"Found {len(results)} valid pairs, selected top {len(top_pairs)}")
    return set(top_pairs)


def get_frame_range(tracklets):
    """Get the min and max frame numbers from tracklets."""
    min_frame = float('inf')
    max_frame = 0
    
    for tracklet in tracklets:
        if tracklet['frames']:
            min_frame = min(min_frame, min(tracklet['frames']))
            max_frame = max(max_frame, max(tracklet['frames']))
    
    return int(min_frame), int(max_frame)


def draw_tracklet_on_field(field_img, tracklet, current_frame, matched_tracklet_ids):
    """
    Draw a single tracklet on the field image.
    
    Args:
        field_img: Field image to draw on
        tracklet: Tracklet dictionary
        current_frame: Current frame index
        matched_tracklet_ids: Set of tracklet IDs that are in matched pairs
    """
    if not tracklet['frames'] or tracklet['frames'][0] > current_frame:
        return
    
    last_frame = tracklet['frames'][-1] if tracklet['frames'] else 0
    is_active = last_frame >= current_frame - TIMEOUT_FRAMES
    
    # Check if this tracklet is in a matched pair
    is_matched = tracklet['tracklet_id'] in matched_tracklet_ids
    
    # Choose color
    if is_matched:
        color = MATCHED_COLOR if is_active else MATCHED_COLOR_INACTIVE
    else:
        color_class = tracklet['color_class']
        color = ACTIVE_COLORS[color_class] if is_active else INACTIVE_COLORS[color_class]
    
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
            
            # Thicker line for matched tracklets
            thickness = 4 if is_matched and is_active else 3 if is_active else 2
            cv2.line(field_img, pt1, pt2, color, thickness)
    
    # Draw current position
    last_pos = positions_to_draw[-1]
    x, y = int(last_pos[0]), int(last_pos[1])
    
    view_type = tracklet.get('view_type', 'top')
    if view_type == "top":
        # Square for full-field camera tracklets
        size = 12 if is_matched and is_active else 10 if is_active else 6
        cv2.rectangle(field_img, (x - size, y - size), (x + size, y + size), color, -1)
        cv2.rectangle(field_img, (x - size, y - size), (x + size, y + size), (255, 255, 255), 2)
    else:
        # Circle for side-view camera tracklets
        radius = 12 if is_matched and is_active else 10 if is_active else 6
        cv2.circle(field_img, (x, y), radius, color, -1)
        cv2.circle(field_img, (x, y), radius + 1, (255, 255, 255), 2)
    
    # Draw tracklet ID
    if is_active:
        # Larger font for matched tracklets
        font_scale = 0.7 if is_matched else 0.6
        thickness = 3 if is_matched else 2
        cv2.putText(
            field_img,
            str(tracklet['tracklet_id']),
            (x + 15, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            color,
            thickness
        )


def add_info_overlay(field_img, frame_idx, tracklets, matched_tracklet_ids):
    """Add information overlay to field image."""
    # Count active tracklets
    active_count = 0
    matched_active_count = 0
    for tracklet in tracklets:
        if tracklet['frames']:
            last_frame = tracklet['frames'][-1]
            if last_frame >= frame_idx - TIMEOUT_FRAMES and tracklet['frames'][0] <= frame_idx:
                active_count += 1
                if tracklet['tracklet_id'] in matched_tracklet_ids:
                    matched_active_count += 1
    
    # Dark background for text
    overlay = field_img.copy()
    cv2.rectangle(overlay, (10, 10), (650, 120), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.7, field_img, 0.3, 0, field_img)
    
    # Title
    cv2.putText(
        field_img,
        "Matched Tracklet Pairs - Top-Down Field View",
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
    
    # Matched tracklets info
    cv2.putText(
        field_img,
        f"Matched Pairs (Yellow): {matched_active_count} active, {len(matched_tracklet_ids)} total",
        (20, 95),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 255),  # Yellow
        1
    )


def visualize_tracklets():
    """Main visualization function."""
    # Load tracklets
    print(f"Loading tracklets from: {TRACKLETS_FILE}")
    tracklets = load_tracklets(TRACKLETS_FILE)
    
    # Find top matched pairs
    top_pairs = find_top_pairs(tracklets, top_n=TOP_N)
    
    # Create set of all tracklet IDs that are in matched pairs
    matched_tracklet_ids = set()
    for pair in top_pairs:
        matched_tracklet_ids.add(pair[0])
        matched_tracklet_ids.add(pair[1])
    
    print(f"\nHighlighting {len(matched_tracklet_ids)} tracklets from {len(top_pairs)} matched pairs")
    
    # Load perspective transformer
    print(f"Loading perspective transformer for event: {EVENT_KEY}")
    perspective = PerspectiveTransformer(EVENT_KEY)
    
    # Get frame range
    min_frame, max_frame = get_frame_range(tracklets)
    print(f"Frame range: {min_frame} to {max_frame} ({max_frame - min_frame + 1} frames)")
    
    # Get field image dimensions
    sample_field_img = perspective.get_field_image_copy()
    height, width = sample_field_img.shape[:2]
    
    # Setup video writer
    OUTPUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    video_writer = cv2.VideoWriter(str(OUTPUT_VIDEO), fourcc, FPS, (width, height))
    
    if not video_writer.isOpened():
        print(f"Error: Could not open video writer for {OUTPUT_VIDEO}")
        return
    
    print(f"\nWriting video to: {OUTPUT_VIDEO}")
    print(f"Video dimensions: {width}x{height} @ {FPS} FPS")
    
    # Create window if showing live visualization
    if SHOW_WINDOW:
        window_name = 'Matched Tracklet Pairs Visualization'
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 1400, 800)
        
        # Calculate delay for FPS
        delay = int(1000 / FPS)
        
        print("\nControls:")
        print("  SPACE - Pause/Resume")
        print("  ESC   - Exit")
        print("  RIGHT - Next frame (when paused)")
        print("  LEFT  - Previous frame (when paused)")
        print("\nYellow = Matched pairs (top 20)")
        print("Blue/Red = Unmatched tracklets")
        print("\nStarting visualization...")
    else:
        print("\nGenerating video (no window display)...")
        print("This may take a moment...")
    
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
                draw_tracklet_on_field(field_img, tracklet, current_frame, matched_tracklet_ids)
            
            # Add info overlay
            add_info_overlay(field_img, current_frame, tracklets, matched_tracklet_ids)
            
            # Write frame to video
            video_writer.write(field_img)
            
            # Display if window is enabled
            if SHOW_WINDOW:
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
            else:
                # No window - just progress through frames
                current_frame += 1
                # Show progress every 100 frames
                if (current_frame - min_frame) % 100 == 0:
                    progress = (current_frame - min_frame) / (max_frame - min_frame) * 100
                    print(f"Progress: {progress:.1f}% (frame {current_frame}/{max_frame})")
    
    finally:
        # Release video writer
        video_writer.release()
        print(f"\nVideo saved to: {OUTPUT_VIDEO}")
        
        # Cleanup window if it was created
        if SHOW_WINDOW:
            cv2.destroyAllWindows()
        
        print("Visualization complete!")


if __name__ == "__main__":
    visualize_tracklets()

