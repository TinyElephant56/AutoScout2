"""
Weight Tuning Script - Evaluate multiple tracklet pairs across all metrics.
Computes Movement, Consistency, Distance, and Direction scores for each pair.
"""

import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple


# Configuration
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / "2025cave_f1m1" / "kalman_tracklets.json"

# Scale parameters for distance metric
# In multi-camera setups, expect systematic offsets of 50-150px
# We want to be more tolerant of these offsets
TYPICAL_OFFSET_PIXELS = 100  # Typical cross-camera offset
EPSILON = 1e-6

# ============================================================================
# SCORING WEIGHTS - TUNE THESE FOR BEST SEPARATION
# ============================================================================
# Weights for the four metrics (should sum to 1.0)
WEIGHT_MOVEMENT = 0.20
WEIGHT_CONSISTENCY = 0.35
WEIGHT_DISTANCE = 0.20
WEIGHT_DIRECTION = 0.25

# Verify weights sum to 1.0
assert abs(WEIGHT_MOVEMENT + WEIGHT_CONSISTENCY + WEIGHT_DISTANCE + WEIGHT_DIRECTION - 1.0) < 0.01, \
    "Weights must sum to 1.0"

# Tracklet pairs to evaluate
# Format: (pair, is_good_match)
GOOD_MATCHES = [
    [38, 21],
    [7, 44],
    [8, 42],
    [8, 62],
    [88, 76],
    [117, 116],
    [101, 127],
    [155, 150],
    [156, 154],
    [158, 171],
    [170, 190],
    [193, 196],
    [217, 214],
    [220, 222],
    [282, 287],
    [305, 301],
    [313, 332],
    [392, 388],
    [401, 384],
    [429, 417],
    [487, 494],
]

BAD_MATCHES = [
    [4, 3],
    [8, 18],
    [76, 57],
    [107, 120],
    [124, 101],
    [140, 136],
    [157, 156],
    [158, 174],
    [200, 193],
    [224, 230],
    [269, 271],
    [284, 299],
    [321, 317],
    [355, 377],
    [379, 375],
    [388, 379],
    [403, 377],
    [417, 434],
]

# Combine all pairs with labels
TRACKLET_PAIRS = [(pair, True) for pair in GOOD_MATCHES] + [(pair, False) for pair in BAD_MATCHES]


def load_tracklets(tracklets_file):
    """Load tracklets from JSON file."""
    with open(tracklets_file, 'r') as f:
        tracklets = json.load(f)
    return tracklets


def get_tracklet_by_id(tracklets, tracklet_id):
    """Get a specific tracklet by ID."""
    for tracklet in tracklets:
        if tracklet['tracklet_id'] == tracklet_id:
            return tracklet
    return None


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


def calculate_movement_score(tracklet_a, tracklet_b):
    """
    Calculate Movement/Overlap Strength.
    M = min(L_A, L_B) / (max(L_A, L_B) + epsilon)
    """
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if not overlap_data:
        return {
            'movement_score': 0.0,
            'num_overlap_frames': 0,
            'path_length_a': 0.0,
            'path_length_b': 0.0
        }
    
    # Extract positions in overlap window
    positions_a = [tracklet_a['field_positions'][item['idx_a']] for item in overlap_data]
    positions_b = [tracklet_b['field_positions'][item['idx_b']] for item in overlap_data]
    
    # Calculate path lengths
    L_A = calculate_path_length(positions_a)
    L_B = calculate_path_length(positions_b)
    
    # Calculate movement strength
    if max(L_A, L_B) < EPSILON:
        M = 0.0
    else:
        M = min(L_A, L_B) / (max(L_A, L_B) + EPSILON)
    
    return {
        'movement_score': M,
        'num_overlap_frames': len(overlap_data),
        'path_length_a': L_A,
        'path_length_b': L_B
    }


def calculate_alignment_scores(tracklet_a, tracklet_b):
    """
    Calculate Consistency and Distance scores.
    """
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if not overlap_data:
        return {
            'consistency_score': 0.0,
            'distance_score': 0.0,
            'median_offset': 0.0,
            'std_offset': 0.0
        }
    
    # Calculate distances at each overlapping frame
    distances = []
    for item in overlap_data:
        pos_a = np.array(tracklet_a['field_positions'][item['idx_a']])
        pos_b = np.array(tracklet_b['field_positions'][item['idx_b']])
        distance = np.linalg.norm(pos_a - pos_b)
        distances.append(distance)
    
    distances = np.array(distances)
    
    # Calculate statistics
    median_offset = np.median(distances)
    std_offset = np.std(distances)
    
    # Consistency score
    consistency_ratio = std_offset / (median_offset + EPSILON)
    consistency_score = np.exp(-3.0 * consistency_ratio)
    
    # Distance score (adjusted for multi-camera tolerance)
    # OLD: distance_score = exp(-1.5 * (offset / 30px))
    #      This was too harsh - 100px offset gave score of 0.005
    # 
    # NEW: distance_score = exp(-0.8 * (offset / 100px))
    #      More tolerant - 100px offset gives score of 0.45
    #                    - 50px offset gives score of 0.67
    #                    - 150px offset gives score of 0.30
    normalized_median = median_offset / TYPICAL_OFFSET_PIXELS
    distance_score = np.exp(-0.8 * normalized_median)
    
    return {
        'consistency_score': consistency_score,
        'distance_score': distance_score,
        'median_offset': median_offset,
        'std_offset': std_offset,
        'consistency_ratio': consistency_ratio
    }


def calculate_direction_score(tracklet_a, tracklet_b):
    """
    Calculate Direction Alignment score.
    Direction Score = (mean_cosine + 1) / 2
    """
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if len(overlap_data) < 2:
        return {
            'direction_score': 0.5,  # Neutral
            'mean_cosine': 0.0,
            'num_velocity_pairs': 0
        }
    
    # Calculate velocity vectors and cosine similarities
    cosine_similarities = []
    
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
        
        # Skip if either robot is stationary
        if mag_a < 1e-6 or mag_b < 1e-6:
            continue
        
        # Calculate cosine similarity
        dot_product = np.dot(v_a, v_b)
        cosine = dot_product / (mag_a * mag_b)
        cosine = np.clip(cosine, -1.0, 1.0)
        
        cosine_similarities.append(cosine)
    
    if len(cosine_similarities) == 0:
        return {
            'direction_score': 0.5,
            'mean_cosine': 0.0,
            'num_velocity_pairs': 0
        }
    
    cosine_similarities = np.array(cosine_similarities)
    mean_cosine = np.mean(cosine_similarities)
    direction_score = (mean_cosine + 1.0) / 2.0
    
    return {
        'direction_score': direction_score,
        'mean_cosine': mean_cosine,
        'num_velocity_pairs': len(cosine_similarities)
    }


def evaluate_tracklet_pair(tracklets, pair_id_a, pair_id_b, is_good_match=None):
    """Evaluate a single tracklet pair across all metrics."""
    tracklet_a = get_tracklet_by_id(tracklets, pair_id_a)
    tracklet_b = get_tracklet_by_id(tracklets, pair_id_b)
    
    if not tracklet_a or not tracklet_b:
        return None
    
    # Calculate all metrics
    movement_result = calculate_movement_score(tracklet_a, tracklet_b)
    alignment_result = calculate_alignment_scores(tracklet_a, tracklet_b)
    direction_result = calculate_direction_score(tracklet_a, tracklet_b)
    
    # Calculate combined score using configured weights
    combined_score = (
        WEIGHT_MOVEMENT * movement_result['movement_score'] +
        WEIGHT_CONSISTENCY * alignment_result['consistency_score'] +
        WEIGHT_DISTANCE * alignment_result['distance_score'] +
        WEIGHT_DIRECTION * direction_result['direction_score']
    )
    
    return {
        'pair': [pair_id_a, pair_id_b],
        'is_good_match': is_good_match,
        'color_a': tracklet_a['color_class'],
        'color_b': tracklet_b['color_class'],
        'view_a': tracklet_a['view_type'],
        'view_b': tracklet_b['view_type'],
        'overlap_frames': movement_result['num_overlap_frames'],
        
        # Four primary metrics (0-1 scale)
        'movement_score': movement_result['movement_score'],
        'consistency_score': alignment_result['consistency_score'],
        'distance_score': alignment_result['distance_score'],
        'direction_score': direction_result['direction_score'],
        
        # Combined score
        'combined_score': combined_score,
        
        # Additional details
        'path_length_a': movement_result['path_length_a'],
        'path_length_b': movement_result['path_length_b'],
        'median_offset': alignment_result['median_offset'],
        'std_offset': alignment_result['std_offset'],
        'mean_cosine': direction_result['mean_cosine']
    }


def print_results_table(results):
    """Print results in a formatted table."""
    print("\n" + "="*135)
    print("TRACKLET PAIR EVALUATION - ALL METRICS")
    print("="*135)
    print("\nMetrics (0-1 scale):")
    print("  Movement:    Min/Max path length ratio in overlap")
    print("  Consistency: How stable the offset is (low std/median)")
    print("  Distance:    How close paths are spatially (tolerant of 50-150px cross-camera offsets)")
    print("  Direction:   How aligned the movement directions are (cosine similarity)")
    print(f"\n📊 Weights: Movement={WEIGHT_MOVEMENT:.2f}, Consistency={WEIGHT_CONSISTENCY:.2f}, Distance={WEIGHT_DISTANCE:.2f}, Direction={WEIGHT_DIRECTION:.2f}")
    print(f"📊 Distance Metric: exp(-0.8 × offset/100px) → 50px=0.67, 100px=0.45, 150px=0.30")
    print("="*135)
    
    # Header
    print(f"\n{'Pair':^10} {'Label':^7} {'Color':^10} {'View':^12} {'Frames':>7} {'Movement':>10} {'Consist':>10} {'Distance':>10} {'Direction':>10} {'Combined':>10}")
    print("-" * 135)
    
    # Sort by combined score
    results_sorted = sorted(results, key=lambda x: x['combined_score'], reverse=True)
    
    for result in results_sorted:
        pair_str = f"{result['pair'][0]}-{result['pair'][1]}"
        label_str = "GOOD" if result['is_good_match'] else "BAD"
        label_icon = "✓" if result['is_good_match'] else "✗"
        color_str = f"{result['color_a'][0]}{result['color_b'][0]}"  # First letters
        view_str = f"{result['view_a'][0]}{result['view_b'][0]}"      # First letters
        
        # Color indicators
        mov_icon = "🟢" if result['movement_score'] > 0.7 else "🟡" if result['movement_score'] > 0.4 else "🔴"
        con_icon = "🟢" if result['consistency_score'] > 0.7 else "🟡" if result['consistency_score'] > 0.4 else "🔴"
        dis_icon = "🟢" if result['distance_score'] > 0.7 else "🟡" if result['distance_score'] > 0.4 else "🔴"
        dir_icon = "🟢" if result['direction_score'] > 0.7 else "🟡" if result['direction_score'] > 0.4 else "🔴"
        
        combined = result['combined_score']
        
        print(f"{pair_str:^10} {label_icon:^7} {color_str:^10} {view_str:^12} {result['overlap_frames']:>7} "
              f"{result['movement_score']:>9.4f}{mov_icon} "
              f"{result['consistency_score']:>9.4f}{con_icon} "
              f"{result['distance_score']:>9.4f}{dis_icon} "
              f"{result['direction_score']:>9.4f}{dir_icon} "
              f"{combined:>9.4f}")
    
    print("-" * 135)
    print("\nColor/View Legend:")
    print("  Color: b=blue, r=red")
    print("  View:  t=top, s=side")
    print("\nScore Indicators: 🟢 High (>0.7)  🟡 Medium (0.4-0.7)  🔴 Low (<0.4)")
    print("Label: ✓ GOOD (ground truth positive), ✗ BAD (ground truth negative)")


def print_detailed_table(results):
    """Print detailed statistics table."""
    print("\n" + "="*140)
    print("DETAILED STATISTICS")
    print("="*140)
    print(f"\n{'Pair':^10} {'Overlap':>8} {'Path A':>10} {'Path B':>10} {'Offset':>10} {'Std Off':>10} {'Cosine':>10} {'Status':^15}")
    print("-" * 140)
    
    for result in results:
        pair_str = f"{result['pair'][0]}-{result['pair'][1]}"
        
        # Determine overall status
        combined = 0.25 * (result['movement_score'] + result['consistency_score'] + 
                          result['distance_score'] + result['direction_score'])
        
        if combined > 0.65:
            status = "✓ Good Match"
        elif combined > 0.4:
            status = "⚠ Maybe"
        else:
            status = "✗ Poor"
        
        print(f"{pair_str:^10} {result['overlap_frames']:>8} "
              f"{result['path_length_a']:>9.1f}px {result['path_length_b']:>9.1f}px "
              f"{result['median_offset']:>9.1f}px {result['std_offset']:>9.1f}px "
              f"{result['mean_cosine']:>9.3f} {status:^15}")
    
    print("-" * 140)


def analyze_separation(results):
    """Analyze separation between good and bad matches."""
    print("\n" + "="*120)
    print("SEPARATION ANALYSIS - GOOD vs BAD MATCHES")
    print("="*120)
    
    # Separate good and bad matches
    good_results = [r for r in results if r['is_good_match']]
    bad_results = [r for r in results if not r['is_good_match']]
    
    if not good_results or not bad_results:
        print("\n⚠️  Need both good and bad matches for separation analysis")
        return
    
    # Calculate statistics
    good_scores = [r['combined_score'] for r in good_results]
    bad_scores = [r['combined_score'] for r in bad_results]
    
    good_mean = np.mean(good_scores)
    good_median = np.median(good_scores)
    good_std = np.std(good_scores)
    good_min = np.min(good_scores)
    good_max = np.max(good_scores)
    
    bad_mean = np.mean(bad_scores)
    bad_median = np.median(bad_scores)
    bad_std = np.std(bad_scores)
    bad_min = np.min(bad_scores)
    bad_max = np.max(bad_scores)
    
    # Calculate separation metrics
    gap = good_mean - bad_mean
    overlap_min = max(bad_min, good_min)
    overlap_max = min(bad_max, good_max)
    has_overlap = overlap_min <= overlap_max
    
    print(f"\n📊 GOOD MATCHES ({len(good_results)} pairs):")
    print(f"  Mean:   {good_mean:.4f}")
    print(f"  Median: {good_median:.4f}")
    print(f"  Std:    {good_std:.4f}")
    print(f"  Range:  {good_min:.4f} to {good_max:.4f}")
    
    print(f"\n📊 BAD MATCHES ({len(bad_results)} pairs):")
    print(f"  Mean:   {bad_mean:.4f}")
    print(f"  Median: {bad_median:.4f}")
    print(f"  Std:    {bad_std:.4f}")
    print(f"  Range:  {bad_min:.4f} to {bad_max:.4f}")
    
    print(f"\n📏 SEPARATION METRICS:")
    print(f"  Gap (good_mean - bad_mean): {gap:.4f}")
    if has_overlap:
        print(f"  ⚠️  Range Overlap: {overlap_min:.4f} to {overlap_max:.4f}")
    else:
        print(f"  ✓ No Overlap! Clean separation at ~{bad_max:.4f}")
    
    # Calculate best threshold
    best_threshold = (good_min + bad_max) / 2 if not has_overlap else (good_mean + bad_mean) / 2
    
    # Calculate accuracy at best threshold
    correct_good = sum(1 for score in good_scores if score >= best_threshold)
    correct_bad = sum(1 for score in bad_scores if score < best_threshold)
    accuracy = (correct_good + correct_bad) / (len(good_scores) + len(bad_scores))
    
    print(f"\n🎯 CLASSIFICATION PERFORMANCE:")
    print(f"  Best Threshold: {best_threshold:.4f}")
    print(f"  Accuracy: {accuracy*100:.1f}%")
    print(f"  Good Matches Correct: {correct_good}/{len(good_scores)} ({correct_good/len(good_scores)*100:.1f}%)")
    print(f"  Bad Matches Correct: {correct_bad}/{len(bad_scores)} ({correct_bad/len(bad_scores)*100:.1f}%)")
    
    # Visual histogram
    print(f"\n📊 DISTRIBUTION:")
    print(f"  Score Range: 0.0 {'─'*40} 1.0")
    
    # Create bins
    bins = np.linspace(0, 1, 41)
    good_hist, _ = np.histogram(good_scores, bins=bins)
    bad_hist, _ = np.histogram(bad_scores, bins=bins)
    
    # Find max count for scaling
    max_count = max(max(good_hist), max(bad_hist))
    
    # Print histogram (sample every 4th bin for display)
    for i in range(0, len(bins)-1, 4):
        bin_center = (bins[i] + bins[i+4]) / 2
        good_bar = int(sum(good_hist[i:i+4]) / max_count * 20) if max_count > 0 else 0
        bad_bar = int(sum(bad_hist[i:i+4]) / max_count * 20) if max_count > 0 else 0
        print(f"  {bin_center:.2f} │ Good: {'█'*good_bar:20s} Bad: {'█'*bad_bar:20s}")
    
    print("-" * 120)
    
    return {
        'gap': gap,
        'accuracy': accuracy,
        'best_threshold': best_threshold,
        'has_overlap': has_overlap
    }


def analyze_weights(results):
    """Analyze what weights might work best."""
    print("\n" + "="*120)
    print("WEIGHT SENSITIVITY ANALYSIS")
    print("="*120)
    
    # Try different weight combinations
    weight_configs = [
        ("Equal Weights", [0.25, 0.25, 0.25, 0.25]),
        ("Favor Consistency", [0.15, 0.45, 0.15, 0.25]),
        ("Favor Distance", [0.15, 0.20, 0.45, 0.20]),
        ("Favor Direction", [0.15, 0.25, 0.20, 0.40]),
        ("Multi-Camera (Con+Dir)", [0.15, 0.40, 0.10, 0.35]),
        ("Same-Camera (Dis+Mov)", [0.30, 0.15, 0.40, 0.15])
    ]
    
    print(f"\n{'Config':^25} {'Top 5 Pairs':^80}")
    print("-" * 120)
    
    for name, weights in weight_configs:
        w_mov, w_con, w_dis, w_dir = weights
        
        # Calculate combined scores
        scored_pairs = []
        for result in results:
            combined = (w_mov * result['movement_score'] + 
                       w_con * result['consistency_score'] +
                       w_dis * result['distance_score'] +
                       w_dir * result['direction_score'])
            scored_pairs.append((result['pair'], combined))
        
        # Sort and get top 5
        scored_pairs.sort(key=lambda x: x[1], reverse=True)
        top_5 = [f"{pair[0]}-{pair[1]} ({score:.3f})" for pair, score in scored_pairs[:5]]
        
        weight_str = f"[{w_mov:.2f}, {w_con:.2f}, {w_dis:.2f}, {w_dir:.2f}]"
        print(f"{name:20} {weight_str:20} {', '.join(top_5)}")
    
    print("-" * 120)


def main():
    """Main evaluation function."""
    print("Loading Kalman tracklets...")
    tracklets = load_tracklets(TRACKLETS_FILE)
    print(f"Loaded {len(tracklets)} tracklets")
    
    print(f"\nEvaluating {len(TRACKLET_PAIRS)} tracklet pairs...")
    print(f"  Good matches: {len(GOOD_MATCHES)}")
    print(f"  Bad matches: {len(BAD_MATCHES)}")
    
    results = []
    for pair, is_good in TRACKLET_PAIRS:
        result = evaluate_tracklet_pair(tracklets, pair[0], pair[1], is_good_match=is_good)
        if result:
            results.append(result)
            label = "GOOD" if is_good else "BAD"
            print(f"  ✓ Pair {pair[0]}-{pair[1]} ({label}): {result['overlap_frames']} overlapping frames, score={result['combined_score']:.4f}")
        else:
            print(f"  ✗ Pair {pair[0]}-{pair[1]}: Tracklet not found")
    
    if not results:
        print("No valid results to display!")
        return
    
    # Print results
    print_results_table(results)
    analyze_separation(results)
    print_detailed_table(results)
    analyze_weights(results)
    
    # Save results to file
    output_file = Path(__file__).parent / "matches.txt"
    with open(output_file, 'w') as f:
        f.write("TRACKLET PAIR EVALUATION RESULTS\n")
        f.write("="*80 + "\n\n")
        for result in results:
            f.write(f"Pair {result['pair'][0]}-{result['pair'][1]}:\n")
            f.write(f"  Movement:    {result['movement_score']:.4f}\n")
            f.write(f"  Consistency: {result['consistency_score']:.4f}\n")
            f.write(f"  Distance:    {result['distance_score']:.4f}\n")
            f.write(f"  Direction:   {result['direction_score']:.4f}\n")
            f.write(f"  Overlap:     {result['overlap_frames']} frames\n\n")
    
    print(f"\n✓ Results saved to {output_file}")


if __name__ == "__main__":
    main()

