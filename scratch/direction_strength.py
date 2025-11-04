"""
Script to compute Direction Alignment between tracklet pairs.
Measures if both paths are moving in the same direction at each moment.
Compares tracklets 21 and 25 from Kalman tracklets.
"""

import json
import numpy as np
from pathlib import Path


# Configuration
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / "2025cave_f1m1" / "kalman_tracklets.json"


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
        list: List of dicts with frame, idx_a, idx_b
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


def calculate_direction_alignment(tracklet_a, tracklet_b):
    """
    Calculate Direction Alignment between two tracklets.
    
    For each consecutive pair of frames in the overlap window:
        v_i^A = a(t_{i+1}) - a(t_i)
        v_i^B = b(t_{i+1}) - b(t_i)
        
        c_i = (v_i^A · v_i^B) / (||v_i^A|| ||v_i^B||)  # Cosine similarity
    
    Then:
        C = average(c_i) over all i
        Direction Score = (C + 1) / 2  # Map [-1, 1] to [0, 1]
    
    Returns:
        dict: Contains direction alignment metrics
    """
    # Find temporal overlap
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if len(overlap_data) < 2:
        return {
            'has_overlap': False,
            'num_overlap_frames': len(overlap_data),
            'num_velocity_pairs': 0,
            'cosine_similarities': [],
            'mean_cosine': 0.0,
            'median_cosine': 0.0,
            'std_cosine': 0.0,
            'direction_score': 0.5,  # Neutral score when no data
            'same_direction_ratio': 0.0,
            'opposite_direction_ratio': 0.0
        }
    
    # Calculate velocity vectors and cosine similarities
    cosine_similarities = []
    velocities_a = []
    velocities_b = []
    
    for i in range(len(overlap_data) - 1):
        # Get consecutive positions
        pos_a_curr = np.array(tracklet_a['field_positions'][overlap_data[i]['idx_a']])
        pos_a_next = np.array(tracklet_a['field_positions'][overlap_data[i+1]['idx_a']])
        
        pos_b_curr = np.array(tracklet_b['field_positions'][overlap_data[i]['idx_b']])
        pos_b_next = np.array(tracklet_b['field_positions'][overlap_data[i+1]['idx_b']])
        
        # Calculate velocity vectors
        v_a = pos_a_next - pos_a_curr
        v_b = pos_b_next - pos_b_curr
        
        # Calculate magnitudes
        mag_a = np.linalg.norm(v_a)
        mag_b = np.linalg.norm(v_b)
        
        # Skip if either robot is stationary (very small movement)
        if mag_a < 1e-6 or mag_b < 1e-6:
            continue
        
        # Calculate cosine similarity (dot product / magnitudes)
        dot_product = np.dot(v_a, v_b)
        cosine = dot_product / (mag_a * mag_b)
        
        # Clamp to [-1, 1] to handle numerical errors
        cosine = np.clip(cosine, -1.0, 1.0)
        
        cosine_similarities.append(cosine)
        velocities_a.append(v_a.tolist())
        velocities_b.append(v_b.tolist())
    
    if len(cosine_similarities) == 0:
        return {
            'has_overlap': True,
            'num_overlap_frames': len(overlap_data),
            'num_velocity_pairs': 0,
            'cosine_similarities': [],
            'mean_cosine': 0.0,
            'median_cosine': 0.0,
            'std_cosine': 0.0,
            'direction_score': 0.5,  # Neutral score when robots are stationary
            'same_direction_ratio': 0.0,
            'opposite_direction_ratio': 0.0
        }
    
    cosine_similarities = np.array(cosine_similarities)
    
    # Calculate statistics
    mean_cosine = np.mean(cosine_similarities)
    median_cosine = np.median(cosine_similarities)
    std_cosine = np.std(cosine_similarities)
    
    # Calculate direction ratios
    same_direction = np.sum(cosine_similarities > 0.5)  # cosine > 0.5 means angle < 60°
    opposite_direction = np.sum(cosine_similarities < -0.5)  # cosine < -0.5 means angle > 120°
    same_direction_ratio = same_direction / len(cosine_similarities)
    opposite_direction_ratio = opposite_direction / len(cosine_similarities)
    
    # ========================================================================
    # DIRECTION SCORE (0-1)
    # ========================================================================
    # Map mean cosine from [-1, 1] to [0, 1]
    # -1 (opposite) → 0.0
    #  0 (perpendicular) → 0.5
    # +1 (same direction) → 1.0
    direction_score = (mean_cosine + 1.0) / 2.0
    
    return {
        'has_overlap': True,
        'num_overlap_frames': len(overlap_data),
        'num_velocity_pairs': len(cosine_similarities),
        'cosine_similarities': cosine_similarities.tolist(),
        'velocities_a': velocities_a,
        'velocities_b': velocities_b,
        
        # Statistics
        'mean_cosine': mean_cosine,
        'median_cosine': median_cosine,
        'std_cosine': std_cosine,
        'min_cosine': np.min(cosine_similarities),
        'max_cosine': np.max(cosine_similarities),
        
        # PRIMARY METRIC (0-1 scale)
        'direction_score': direction_score,
        
        # Additional metrics
        'same_direction_ratio': same_direction_ratio,
        'opposite_direction_ratio': opposite_direction_ratio
    }


def print_tracklet_info(tracklet):
    """Print basic info about a tracklet."""
    print(f"\n  Tracklet ID: {tracklet['tracklet_id']}")
    print(f"  Color: {tracklet['color_class']}")
    print(f"  View Type: {tracklet['view_type']}")
    print(f"  Total Frames: {len(tracklet['frames'])}")
    print(f"  Frame Range: {tracklet['frames'][0]} to {tracklet['frames'][-1]}")
    print(f"  Total Positions: {len(tracklet['field_positions'])}")


def print_direction_analysis(result, tracklet_a_id, tracklet_b_id):
    """Print detailed direction alignment analysis."""
    print("\n" + "="*70)
    print(f"DIRECTION ALIGNMENT ANALYSIS")
    print(f"Tracklet {tracklet_a_id} vs Tracklet {tracklet_b_id}")
    print("="*70)
    
    if not result['has_overlap']:
        print("\n❌ NO TEMPORAL OVERLAP")
        print("These tracklets do not exist at the same time.")
        return
    
    if result['num_velocity_pairs'] == 0:
        print("\n⚠️  NO MOVEMENT DATA")
        print("Robots appear stationary or have insufficient consecutive frames.")
        return
    
    print(f"\n✓ Temporal Overlap Found")
    print(f"  Number of Overlapping Frames: {result['num_overlap_frames']}")
    print(f"  Number of Velocity Pairs: {result['num_velocity_pairs']}")
    
    print(f"\n📐 Cosine Similarity Statistics:")
    print(f"  Mean Cosine:   {result['mean_cosine']:7.4f}")
    print(f"  Median Cosine: {result['median_cosine']:7.4f}")
    print(f"  Std Deviation: {result['std_cosine']:7.4f}")
    print(f"  Min Cosine:    {result['min_cosine']:7.4f}")
    print(f"  Max Cosine:    {result['max_cosine']:7.4f}")
    
    print(f"\n🎯 DIRECTION SCORE (0-1 Scale):")
    print(f"\n  ╔══════════════════════════════════════════════════════════╗")
    print(f"  ║  METRIC: DIRECTION ALIGNMENT                             ║")
    print(f"  ╚══════════════════════════════════════════════════════════╝")
    print(f"    Measures: Are both paths moving in the same direction?")
    print(f"    Formula:  (mean_cosine + 1) / 2")
    print(f"    ")
    print(f"    Mean Cosine:  {result['mean_cosine']:7.4f}")
    print(f"    Score:        {result['direction_score']:.4f} {'🟢' if result['direction_score'] > 0.7 else '🟡' if result['direction_score'] > 0.5 else '🔴'}")
    print(f"    ")
    print(f"    Interpretation:")
    if result['direction_score'] > 0.8:
        print(f"      ✓ EXCELLENT (>0.8) - Moving in same direction")
    elif result['direction_score'] > 0.65:
        print(f"      ✓ GOOD (0.65-0.8) - Generally aligned direction")
    elif result['direction_score'] > 0.5:
        print(f"      ⚠ MODERATE (0.5-0.65) - Somewhat aligned")
    elif result['direction_score'] > 0.35:
        print(f"      ⚠ POOR (0.35-0.5) - Mostly perpendicular")
    else:
        print(f"      ✗ OPPOSITE (<0.35) - Moving in opposite directions")
    
    print(f"\n📊 Direction Distribution:")
    print(f"  Same Direction (cosine > 0.5):     {result['same_direction_ratio']*100:.1f}%")
    print(f"  Perpendicular (-0.5 to 0.5):       {(1 - result['same_direction_ratio'] - result['opposite_direction_ratio'])*100:.1f}%")
    print(f"  Opposite Direction (cosine < -0.5): {result['opposite_direction_ratio']*100:.1f}%")
    
    # Visual bar chart
    same_bar = int(result['same_direction_ratio'] * 40)
    opposite_bar = int(result['opposite_direction_ratio'] * 40)
    perp_bar = 40 - same_bar - opposite_bar
    
    print(f"\n  Direction Distribution:")
    print(f"    Same:     {'█' * same_bar}")
    print(f"    Perp:     {'█' * perp_bar}")
    print(f"    Opposite: {'█' * opposite_bar}")
    
    print("\n" + "="*70)


def plot_cosine_over_time(result, tracklet_a_id, tracklet_b_id):
    """Print a simple ASCII visualization of cosine similarity over time."""
    if not result['has_overlap'] or result['num_velocity_pairs'] == 0:
        return
    
    print("\n📈 Cosine Similarity Over Time:")
    print("="*70)
    
    cosines = result['cosine_similarities']
    
    # Sample every N for visualization
    step = max(1, len(cosines) // 40)  # Show ~40 points max
    sampled_cosines = cosines[::step]
    
    print(f"  Index   Cosine    Direction")
    print("  " + "-" * 60)
    
    for i, cosine in enumerate(sampled_cosines):
        # Map [-1, 1] to [0, 40] for bar chart (with midpoint at 20)
        bar_pos = int((cosine + 1) * 20)
        
        # Create bar
        if cosine > 0.5:
            symbol = "→"  # Same direction
            color_indicator = "🟢"
        elif cosine > -0.5:
            symbol = "⊥"  # Perpendicular
            color_indicator = "🟡"
        else:
            symbol = "←"  # Opposite
            color_indicator = "🔴"
        
        bar = " " * 20 + "|" + " " * (bar_pos - 20) + symbol
        
        print(f"  {i*step:5d}   {cosine:6.3f}  {bar} {color_indicator}")
    
    print("  " + "-" * 60)
    print(f"              -1.0           0.0           +1.0")
    print(f"           (opposite)  (perpendicular)  (same)")


def print_usage_guide():
    """Print usage guide for the direction metric."""
    print("\n" + "="*70)
    print("HOW TO USE DIRECTION SCORE")
    print("="*70)
    print("\nThe Direction Score ranges from 0 to 1:")
    print("\n  1.0 - Perfectly aligned (moving in same direction)")
    print("  0.5 - Perpendicular motion (uncorrelated)")
    print("  0.0 - Opposite directions (moving apart)")
    print("\n💡 INTERPRETATION:")
    print("   • High score (>0.7): Same robot or robots moving together")
    print("   • Medium score (0.4-0.7): Somewhat correlated motion")
    print("   • Low score (<0.4): Different robots or opposing motion")
    print("\n📊 Access metric in code:")
    print("   result['direction_score']  # 0-1")
    print("   result['mean_cosine']      # -1 to 1 (raw cosine)")
    print("\n🔗 COMBINE WITH OTHER METRICS:")
    print("   final_score = w1 * consistency + w2 * distance + w3 * direction")
    print("   Example: 0.5 * consistency + 0.3 * distance + 0.2 * direction")
    print("="*70)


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
    
    # Calculate direction alignment
    result = calculate_direction_alignment(tracklet_21, tracklet_25)
    
    # Print analysis
    print_direction_analysis(result, 21, 25)
    
    # Plot cosine over time
    plot_cosine_over_time(result, 21, 25)
    
    # Additional statistics
    if result['num_velocity_pairs'] > 0:
        print("\n📊 Additional Context:")
        
        # Overlap duration
        duration_sec = result['num_overlap_frames'] / 30.0
        print(f"  Overlap Duration: ~{duration_sec:.2f} seconds")
        print(f"  Velocity Samples: {result['num_velocity_pairs']}")
        
        # Percentiles
        cosines = np.array(result['cosine_similarities'])
        p25 = np.percentile(cosines, 25)
        p50 = np.percentile(cosines, 50)
        p75 = np.percentile(cosines, 75)
        
        print(f"\n  Cosine Percentiles:")
        print(f"    25th: {p25:.4f}")
        print(f"    50th: {p50:.4f} (median)")
        print(f"    75th: {p75:.4f}")
    
    # Print usage guide
    print_usage_guide()


if __name__ == "__main__":
    main()

