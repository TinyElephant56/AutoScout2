"""
Script to compute Movement / Overlap Strength between tracklet pairs.
Compares tracklets 21 and 25 from Kalman tracklets.
"""

import json
import numpy as np
from pathlib import Path


# Configuration
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / "2025cave_f1m1" / "kalman_tracklets.json"
EPSILON = 1e-6  # Small constant to avoid division by zero


def load_tracklets(tracklets_file):
    """Load tracklets from JSON file."""
    with open(tracklets_file, 'r') as f:
        tracklets = json.load(f)
    print(f"Loaded {len(tracklets)} tracklets")
    return tracklets


def get_tracklet_by_id(tracklets, tracklet_id):
    """Get a specific tracklet by ID."""
    for tracklet in tracklets:
        if tracklet['tracklet_id'] == tracklet_id:
            return tracklet
    return None


def find_temporal_overlap(tracklet_a, tracklet_b):
    """
    Find the overlapping time window between two tracklets.
    
    Returns:
        tuple: (overlap_frames, indices_a, indices_b)
               overlap_frames: list of frame numbers in the overlap
               indices_a: indices in tracklet_a corresponding to overlap frames
               indices_b: indices in tracklet_b corresponding to overlap frames
    """
    frames_a = set(tracklet_a['frames'])
    frames_b = set(tracklet_b['frames'])
    
    # Find overlapping frames
    overlap_frames = sorted(frames_a.intersection(frames_b))
    
    if not overlap_frames:
        return [], [], []
    
    # Get indices for each tracklet
    indices_a = []
    indices_b = []
    
    for frame in overlap_frames:
        # Find index in tracklet A
        try:
            idx_a = tracklet_a['frames'].index(frame)
            indices_a.append(idx_a)
        except ValueError:
            continue
        
        # Find index in tracklet B
        try:
            idx_b = tracklet_b['frames'].index(frame)
            indices_b.append(idx_b)
        except ValueError:
            continue
    
    return overlap_frames, indices_a, indices_b


def calculate_path_length(positions):
    """
    Calculate total path length from a sequence of positions.
    
    Args:
        positions: List of [x, y] coordinates
    
    Returns:
        float: Total path length
    """
    if len(positions) < 2:
        return 0.0
    
    total_length = 0.0
    for i in range(len(positions) - 1):
        p1 = np.array(positions[i])
        p2 = np.array(positions[i + 1])
        distance = np.linalg.norm(p2 - p1)
        total_length += distance
    
    return total_length


def calculate_movement_overlap_strength(tracklet_a, tracklet_b):
    """
    Calculate Movement / Overlap Strength between two tracklets.
    
    M = min(L_A, L_B) / (max(L_A, L_B) + epsilon)
    
    Where L_A and L_B are the path lengths in the overlapping time window.
    
    Returns:
        dict: Contains overlap info and movement strength metric
    """
    # Find temporal overlap
    overlap_frames, indices_a, indices_b = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if not overlap_frames:
        return {
            'has_overlap': False,
            'overlap_frames': [],
            'num_overlap_frames': 0,
            'path_length_a': 0.0,
            'path_length_b': 0.0,
            'movement_strength': 0.0
        }
    
    # Extract positions in overlap window
    positions_a = [tracklet_a['field_positions'][i] for i in indices_a]
    positions_b = [tracklet_b['field_positions'][i] for i in indices_b]
    
    # Calculate path lengths
    L_A = calculate_path_length(positions_a)
    L_B = calculate_path_length(positions_b)
    
    # Calculate movement strength
    if max(L_A, L_B) < EPSILON:
        M = 0.0  # Both stationary
    else:
        M = min(L_A, L_B) / (max(L_A, L_B) + EPSILON)
    
    return {
        'has_overlap': True,
        'overlap_frames': overlap_frames,
        'num_overlap_frames': len(overlap_frames),
        'overlap_start_frame': overlap_frames[0],
        'overlap_end_frame': overlap_frames[-1],
        'path_length_a': L_A,
        'path_length_b': L_B,
        'movement_strength': M,
        'positions_a': positions_a,
        'positions_b': positions_b
    }


def print_tracklet_info(tracklet):
    """Print basic info about a tracklet."""
    print(f"\n  Tracklet ID: {tracklet['tracklet_id']}")
    print(f"  Color: {tracklet['color_class']}")
    print(f"  View Type: {tracklet['view_type']}")
    print(f"  Total Frames: {len(tracklet['frames'])}")
    print(f"  Frame Range: {tracklet['frames'][0]} to {tracklet['frames'][-1]}")
    print(f"  Total Positions: {len(tracklet['field_positions'])}")


def print_overlap_analysis(result, tracklet_a_id, tracklet_b_id):
    """Print detailed overlap analysis."""
    print("\n" + "="*70)
    print(f"MOVEMENT / OVERLAP STRENGTH ANALYSIS")
    print(f"Tracklet {tracklet_a_id} vs Tracklet {tracklet_b_id}")
    print("="*70)
    
    if not result['has_overlap']:
        print("\n❌ NO TEMPORAL OVERLAP")
        print("These tracklets do not exist at the same time.")
        return
    
    print(f"\n✓ Temporal Overlap Found")
    print(f"  Overlap Window: Frame {result['overlap_start_frame']} to {result['overlap_end_frame']}")
    print(f"  Number of Overlapping Frames: {result['num_overlap_frames']}")
    
    print(f"\n📏 Path Lengths in Overlap Window:")
    print(f"  L_A (Tracklet {tracklet_a_id}): {result['path_length_a']:.2f} pixels")
    print(f"  L_B (Tracklet {tracklet_b_id}): {result['path_length_b']:.2f} pixels")
    
    print(f"\n🎯 Movement / Overlap Strength:")
    print(f"  M = min(L_A, L_B) / (max(L_A, L_B) + ε)")
    print(f"  M = {result['movement_strength']:.4f}")
    
    # Interpret the result
    print(f"\n💡 Interpretation:")
    if result['movement_strength'] > 0.8:
        print(f"  ✓ STRONG MATCH (M > 0.8)")
        print(f"    Both tracklets moved similar distances in the overlap window.")
        print(f"    This is a good candidate for matching.")
    elif result['movement_strength'] > 0.5:
        print(f"  ⚠ MODERATE MATCH (0.5 < M ≤ 0.8)")
        print(f"    Movement patterns are somewhat similar.")
        print(f"    Consider additional features for verification.")
    else:
        print(f"  ❌ POOR MATCH (M ≤ 0.5)")
        print(f"    One tracklet moved significantly more than the other.")
        print(f"    These are likely NOT the same robot.")
    
    # Additional context
    ratio = max(result['path_length_a'], result['path_length_b']) / (min(result['path_length_a'], result['path_length_b']) + EPSILON)
    print(f"\n  Movement Ratio: {ratio:.2f}x")
    if ratio > 2:
        print(f"  → One tracklet moved {ratio:.1f}x more than the other!")
    
    print("\n" + "="*70)


def main():
    """Main function to compare tracklets 21 and 25."""
    # Load tracklets
    print("Loading Kalman tracklets...")
    tracklets = load_tracklets(TRACKLETS_FILE)
    
    # Get specific tracklets
    tracklet_21 = get_tracklet_by_id(tracklets, 21)
    tracklet_25 = get_tracklet_by_id(tracklets, 25)
    
    if not tracklet_21:
        print("❌ Tracklet 21 not found!")
        return
    
    if not tracklet_25:
        print("❌ Tracklet 25 not found!")
        return
    
    # Print tracklet info
    print("\n" + "="*70)
    print("TRACKLET INFORMATION")
    print("="*70)
    
    print("\nTracklet 21:")
    print_tracklet_info(tracklet_21)
    
    print("\nTracklet 25:")
    print_tracklet_info(tracklet_25)
    
    # Calculate overlap strength
    result = calculate_movement_overlap_strength(tracklet_21, tracklet_25)
    
    # Print analysis
    print_overlap_analysis(result, 21, 25)
    
    # Additional statistics
    if result['has_overlap'] and result['num_overlap_frames'] > 1:
        print("\n📊 Additional Statistics:")
        
        # Average velocities
        if result['num_overlap_frames'] > 1:
            avg_velocity_a = result['path_length_a'] / (result['num_overlap_frames'] - 1)
            avg_velocity_b = result['path_length_b'] / (result['num_overlap_frames'] - 1)
            print(f"  Average Movement per Frame:")
            print(f"    Tracklet 21: {avg_velocity_a:.2f} pixels/frame")
            print(f"    Tracklet 25: {avg_velocity_b:.2f} pixels/frame")
        
        # Overlap duration (assuming ~30 fps)
        duration_sec = result['num_overlap_frames'] / 30.0
        print(f"  Overlap Duration: ~{duration_sec:.2f} seconds")


if __name__ == "__main__":
    main()

