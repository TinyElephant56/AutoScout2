"""
Script to compute Alignment / Offset Consistency between tracklet pairs.
Compares tracklets 21 and 25 from Kalman tracklets.
"""

import json
import numpy as np
from pathlib import Path


# Configuration
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / "2025cave_f1m1" / "kalman_tracklets.json"

# Physical constants (in pixels)
# In multi-camera setups, expect systematic offsets of 50-150px
TYPICAL_OFFSET_PIXELS = 100  # Typical cross-camera offset
ALPHA = 1.5  # Decay parameter (deprecated, kept for reference)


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
    """
    frames_a = tracklet_a['frames']
    frames_b = tracklet_b['frames']
    
    # Find overlapping frames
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


def calculate_alignment_consistency(tracklet_a, tracklet_b):
    """
    Calculate Alignment / Offset Consistency between two tracklets.
    
    For each common timestamp:
        d_i = ||a(t_i) - b(t_i)||
    
    Then compute:
        - Median offset (typical distance)
        - Standard deviation (offset variation)
        - MAD (Median Absolute Deviation)
        - Similarity score: S_O = e^(-α * O_med)
    
    Returns:
        dict: Contains alignment metrics
    """
    # Find temporal overlap
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if not overlap_data:
        return {
            'has_overlap': False,
            'num_overlap_frames': 0,
            'distances': [],
            'median_offset': 0.0,
            'std_offset': 0.0,
            'mad_offset': 0.0,
            'min_offset': 0.0,
            'max_offset': 0.0,
            'consistency_ratio': 0.0,
            'mad_ratio': 0.0,
            'normalized_median': 0.0,
            'consistency_score': 0.0,
            'distance_score': 0.0,
            'consistency_score_mad': 0.0,
            'combined_balanced': 0.0,
            'combined_favor_consistency': 0.0,
            'combined_favor_distance': 0.0
        }
    
    # Calculate distances at each overlapping frame
    distances = []
    overlap_frames = []
    positions_a = []
    positions_b = []
    
    for item in overlap_data:
        pos_a = np.array(tracklet_a['field_positions'][item['idx_a']])
        pos_b = np.array(tracklet_b['field_positions'][item['idx_b']])
        
        distance = np.linalg.norm(pos_a - pos_b)
        distances.append(distance)
        overlap_frames.append(item['frame'])
        positions_a.append(pos_a.tolist())
        positions_b.append(pos_b.tolist())
    
    distances = np.array(distances)
    
    # Calculate statistics
    median_offset = np.median(distances)
    std_offset = np.std(distances)
    mad_offset = np.median(np.abs(distances - median_offset))  # Median Absolute Deviation
    min_offset = np.min(distances)
    max_offset = np.max(distances)
    
    # ========================================================================
    # METRIC 1: CONSISTENCY SCORE (0-1)
    # ========================================================================
    # Measures how stable the offset is over time
    # High score = offset stays constant (same robot, different cameras)
    # Low score = offset varies (different robots or poor tracking)
    
    consistency_ratio = std_offset / (median_offset + 1e-6)
    
    # Map to [0, 1] using exponential decay
    # consistency_ratio = 0 → score = 1.0 (perfect consistency)
    # consistency_ratio = 0.3 → score ≈ 0.4
    # consistency_ratio = 0.5 → score ≈ 0.2
    # consistency_ratio = 1.0 → score ≈ 0.05
    consistency_decay = 3.0  # Higher = more aggressive decay
    consistency_score = np.exp(-consistency_decay * consistency_ratio)
    
    # Alternative using MAD (more robust to outliers)
    mad_ratio = mad_offset / (median_offset + 1e-6)
    consistency_score_mad = np.exp(-consistency_decay * mad_ratio)
    
    # ========================================================================
    # METRIC 2: DISTANCE SCORE (0-1)
    # ========================================================================
    # Measures how close the paths are spatially
    # High score = paths close together (small offset)
    # Low score = paths far apart (large offset)
    
    normalized_median = median_offset / TYPICAL_OFFSET_PIXELS
    
    # Map to [0, 1] using exponential decay (UPDATED - more tolerant)
    # Adjusted to be fair for multi-camera setups with systematic offsets
    # normalized_median = 0.5 → score ≈ 0.67 (50px offset)
    # normalized_median = 1.0 → score ≈ 0.45 (100px offset)
    # normalized_median = 1.5 → score ≈ 0.30 (150px offset)
    # normalized_median = 2.0 → score ≈ 0.20 (200px offset)
    distance_decay = 0.8  # Reduced from 1.5 to be more tolerant
    distance_score = np.exp(-distance_decay * normalized_median)
    
    # ========================================================================
    # EXAMPLE COMBINED METRICS (for reference)
    # ========================================================================
    # You can experiment with different weights later
    combined_balanced = 0.5 * consistency_score + 0.5 * distance_score
    combined_favor_consistency = 0.7 * consistency_score + 0.3 * distance_score
    combined_favor_distance = 0.3 * consistency_score + 0.7 * distance_score
    
    return {
        'has_overlap': True,
        'num_overlap_frames': len(overlap_data),
        'overlap_frames': overlap_frames,
        'overlap_start_frame': overlap_frames[0],
        'overlap_end_frame': overlap_frames[-1],
        'distances': distances.tolist(),
        
        # Raw statistics
        'median_offset': median_offset,
        'std_offset': std_offset,
        'mad_offset': mad_offset,
        'min_offset': min_offset,
        'max_offset': max_offset,
        
        # Normalized ratios
        'consistency_ratio': consistency_ratio,
        'mad_ratio': mad_ratio,
        'normalized_median': normalized_median,
        
        # PRIMARY METRICS (0-1 scale)
        'consistency_score': consistency_score,  # How stable is the offset?
        'distance_score': distance_score,        # How close are the paths?
        
        # Alternative consistency metric using MAD
        'consistency_score_mad': consistency_score_mad,
        
        # Example combined metrics
        'combined_balanced': combined_balanced,
        'combined_favor_consistency': combined_favor_consistency,
        'combined_favor_distance': combined_favor_distance,
        
        # Position data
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


def print_alignment_analysis(result, tracklet_a_id, tracklet_b_id):
    """Print detailed alignment analysis."""
    print("\n" + "="*70)
    print(f"ALIGNMENT / OFFSET CONSISTENCY ANALYSIS")
    print(f"Tracklet {tracklet_a_id} vs Tracklet {tracklet_b_id}")
    print("="*70)
    
    if not result['has_overlap']:
        print("\n❌ NO TEMPORAL OVERLAP")
        print("These tracklets do not exist at the same time.")
        return
    
    print(f"\n✓ Temporal Overlap Found")
    print(f"  Overlap Window: Frame {result['overlap_start_frame']} to {result['overlap_end_frame']}")
    print(f"  Number of Overlapping Frames: {result['num_overlap_frames']}")
    
    print(f"\n📏 Distance Statistics (pixels):")
    print(f"  Median Offset:     {result['median_offset']:.2f} px")
    print(f"  Std Deviation:     {result['std_offset']:.2f} px")
    print(f"  MAD (Median Abs Dev): {result['mad_offset']:.2f} px")
    print(f"  Min Distance:      {result['min_offset']:.2f} px")
    print(f"  Max Distance:      {result['max_offset']:.2f} px")
    print(f"  Range:             {result['max_offset'] - result['min_offset']:.2f} px")
    
    print(f"\n📊 Normalized Metrics:")
    print(f"  Typical Offset (scale): {TYPICAL_OFFSET_PIXELS} px")
    print(f"  Normalized Median: {result['normalized_median']:.3f} (median / typical_offset)")
    
    print(f"\n🎯 INDEPENDENT METRICS (0-1 Scale):")
    print(f"\n  ╔══════════════════════════════════════════════════════════╗")
    print(f"  ║  METRIC 1: CONSISTENCY SCORE                             ║")
    print(f"  ╚══════════════════════════════════════════════════════════╝")
    print(f"    Measures: How stable is the offset over time?")
    print(f"    Formula:  e^(-3 × (std / median))")
    print(f"    ")
    print(f"    Consistency Ratio: {result['consistency_ratio']:.4f}")
    print(f"    Score:             {result['consistency_score']:.4f} {'🟢' if result['consistency_score'] > 0.7 else '🟡' if result['consistency_score'] > 0.4 else '🔴'}")
    print(f"    ")
    print(f"    Interpretation:")
    if result['consistency_score'] > 0.7:
        print(f"      ✓ HIGH (>0.7) - Offset is very stable")
    elif result['consistency_score'] > 0.4:
        print(f"      ⚠ MEDIUM (0.4-0.7) - Some variation in offset")
    else:
        print(f"      ✗ LOW (<0.4) - Offset varies significantly")
    
    print(f"\n  ╔══════════════════════════════════════════════════════════╗")
    print(f"  ║  METRIC 2: DISTANCE SCORE                                ║")
    print(f"  ╚══════════════════════════════════════════════════════════╝")
    print(f"    Measures: How close are the paths spatially?")
    print(f"    Formula:  e^(-0.8 × (median_offset / 100px))")
    print(f"    Note:     Tolerant of 50-150px cross-camera offsets")
    print(f"    ")
    print(f"    Normalized Median: {result['normalized_median']:.4f} × typical offset")
    print(f"    Actual Offset:     {result['median_offset']:.1f} px")
    print(f"    Score:             {result['distance_score']:.4f} {'🟢' if result['distance_score'] > 0.7 else '🟡' if result['distance_score'] > 0.4 else '🔴'}")
    print(f"    ")
    print(f"    Interpretation:")
    if result['distance_score'] > 0.7:
        print(f"      ✓ HIGH (>0.7) - Paths are very close")
    elif result['distance_score'] > 0.4:
        print(f"      ⚠ MEDIUM (0.4-0.7) - Paths moderately close")
    else:
        print(f"      ✗ LOW (<0.4) - Paths are far apart")
    
    # Combined metrics examples
    print(f"\n  ╔══════════════════════════════════════════════════════════╗")
    print(f"  ║  EXAMPLE COMBINED METRICS                                ║")
    print(f"  ╚══════════════════════════════════════════════════════════╝")
    print(f"    ")
    print(f"    50% Consistency + 50% Distance:  {result['combined_balanced']:.4f}")
    print(f"    70% Consistency + 30% Distance:  {result['combined_favor_consistency']:.4f}")
    print(f"    30% Consistency + 70% Distance:  {result['combined_favor_distance']:.4f}")
    print(f"    ")
    print(f"    You can use these metrics to create custom weighted combinations.")
    
    # Overall interpretation
    print(f"\n💡 OVERALL INTERPRETATION:")
    
    consistency_score = result['consistency_score']
    distance_score = result['distance_score']
    
    print(f"\n  Consistency: {consistency_score:.3f}  |  Distance: {distance_score:.3f}")
    print(f"  {'█' * int(consistency_score * 40)} {'█' * int(distance_score * 40)}")
    
    if consistency_score > 0.7 and distance_score > 0.7:
        print(f"\n  🎯 EXCELLENT MATCH")
        print(f"     Both metrics are high - paths are close AND consistent.")
        print(f"     Very strong candidate for same robot.")
    elif consistency_score > 0.7 and distance_score <= 0.7:
        print(f"\n  ✓ GOOD MATCH (Different Camera Views)")
        print(f"     High consistency, moderate distance.")
        print(f"     Likely same robot viewed from different cameras with systematic offset.")
    elif consistency_score <= 0.7 and distance_score > 0.7:
        print(f"\n  ⚠ QUESTIONABLE MATCH")
        print(f"     Paths are close but offset varies.")
        print(f"     Could be robots crossing paths or tracking errors.")
    else:
        print(f"\n  ❌ POOR MATCH")
        print(f"     Both metrics are low.")
        print(f"     Unlikely to be the same robot.")
    
    # Distance percentiles
    distances = np.array(result['distances'])
    p25 = np.percentile(distances, 25)
    p50 = np.percentile(distances, 50)
    p75 = np.percentile(distances, 75)
    
    print(f"\n  Distance Percentiles:")
    print(f"    25th: {p25:.2f} px")
    print(f"    50th: {p50:.2f} px (median)")
    print(f"    75th: {p75:.2f} px")
    
    print("\n" + "="*70)


def plot_distance_over_time(result, tracklet_a_id, tracklet_b_id):
    """Print a simple ASCII visualization of distance over time."""
    if not result['has_overlap']:
        return
    
    print("\n📈 Distance Over Time:")
    print("="*70)
    
    distances = result['distances']
    frames = result['overlap_frames']
    
    # Sample every N frames for visualization
    step = max(1, len(distances) // 40)  # Show ~40 points max
    
    sampled_frames = frames[::step]
    sampled_distances = distances[::step]
    
    # Normalize for ASCII plot (0-40 chars wide)
    max_dist = max(sampled_distances)
    min_dist = min(sampled_distances)
    
    if max_dist - min_dist < 1e-6:
        print("  All distances are identical!")
        return
    
    print(f"  Frame   Distance (px)")
    print("  " + "-" * 60)
    
    for frame, dist in zip(sampled_frames, sampled_distances):
        # Normalize to 0-40 range
        normalized = int(40 * (dist - min_dist) / (max_dist - min_dist))
        bar = "█" * normalized
        print(f"  {frame:5d}   {dist:6.2f}  {bar}")
    
    print("  " + "-" * 60)
    print(f"  Range: {min_dist:.2f} to {max_dist:.2f} px")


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
    
    # Calculate alignment consistency
    result = calculate_alignment_consistency(tracklet_21, tracklet_25)
    
    # Print analysis
    print_alignment_analysis(result, 21, 25)
    
    # Plot distance over time
    plot_distance_over_time(result, 21, 25)
    
    # Additional statistics
    if result['has_overlap'] and result['num_overlap_frames'] > 1:
        print("\n📊 Additional Context:")
        
        # Overlap duration
        duration_sec = result['num_overlap_frames'] / 30.0
        print(f"  Overlap Duration: ~{duration_sec:.2f} seconds")
        
        # Average position for each tracklet
        positions_a = np.array(result['positions_a'])
        positions_b = np.array(result['positions_b'])
        
        centroid_a = np.mean(positions_a, axis=0)
        centroid_b = np.mean(positions_b, axis=0)
        
        print(f"\n  Average Positions in Overlap:")
        print(f"    Tracklet 21: ({centroid_a[0]:.1f}, {centroid_a[1]:.1f})")
        print(f"    Tracklet 25: ({centroid_b[0]:.1f}, {centroid_b[1]:.1f})")
        print(f"    Centroid Distance: {np.linalg.norm(centroid_a - centroid_b):.2f} px")
    
    # Print usage instructions
    print("\n" + "="*70)
    print("HOW TO USE THESE METRICS")
    print("="*70)
    print("\nYou have two independent metrics, each ranging from 0 to 1:")
    print("\n1️⃣  CONSISTENCY_SCORE - How stable the offset is over time")
    print("   • High (>0.7): Offset is constant → same robot from different cameras")
    print("   • Low (<0.4): Offset varies → different robots or poor tracking")
    print("\n2️⃣  DISTANCE_SCORE - How close the paths are spatially")
    print("   • High (>0.7): Paths very close → same camera or nearby views")
    print("   • Low (<0.4): Paths far apart → different locations or systematic offset")
    print("\n💡 RECOMMENDED WEIGHTING:")
    print("   For multi-camera matching (side vs top):")
    print("     → Weight consistency heavily: 0.7 × consistency + 0.3 × distance")
    print("\n   For same-camera matching:")
    print("     → Weight distance more: 0.3 × consistency + 0.7 × distance")
    print("\n   Balanced approach:")
    print("     → Equal weights: 0.5 × consistency + 0.5 × distance")
    print("\n📊 Access metrics in code:")
    print("   result['consistency_score']  # 0-1")
    print("   result['distance_score']     # 0-1")
    print("   final_score = w1 * consistency + w2 * distance")
    print("="*70)


if __name__ == "__main__":
    main()

