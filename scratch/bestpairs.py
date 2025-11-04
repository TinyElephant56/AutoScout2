"""
Find Best Tracklet Pairs
Searches all tracklets for temporal overlaps and finds the best matches.
Filters: One top-view, one side-view, same color.
"""

import json
import numpy as np
from pathlib import Path
from typing import List, Tuple


# Configuration
TRACKLETS_FILE = Path(__file__).parent.parent / "data" / "tracklets" / "2025cave_f1m1" / "kalman_tracklets.json"
TYPICAL_OFFSET_PIXELS = 100
EPSILON = 1e-6

# Scoring weights (from weight_tuning.py)
WEIGHT_MOVEMENT = 0.20
WEIGHT_CONSISTENCY = 0.35
WEIGHT_DISTANCE = 0.20
WEIGHT_DIRECTION = 0.25

# Temporal overlap scaling
MAX_OVERLAP_FRAMES = 30  # Overlap frames at which temporal factor = 1.0

# Minimum overlap frames to consider
MIN_OVERLAP_FRAMES = 5


def load_tracklets(tracklets_file):
    """Load tracklets from JSON file."""
    with open(tracklets_file, 'r') as f:
        tracklets = json.load(f)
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
    
    # Consistency score
    consistency_ratio = std_offset / (median_offset + EPSILON)
    consistency_score = np.exp(-3.0 * consistency_ratio)
    
    # Distance score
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
    """Evaluate a tracklet pair and return metrics."""
    overlap_data = find_temporal_overlap(tracklet_a, tracklet_b)
    
    if len(overlap_data) < MIN_OVERLAP_FRAMES:
        return None
    
    # Calculate all metrics
    movement_score = calculate_movement_score(tracklet_a, tracklet_b, overlap_data)
    consistency_score, distance_score = calculate_alignment_scores(tracklet_a, tracklet_b, overlap_data)
    direction_score = calculate_direction_score(tracklet_a, tracklet_b, overlap_data)
    
    # Calculate base combined score (from 4 metrics)
    base_combined_score = (
        WEIGHT_MOVEMENT * movement_score +
        WEIGHT_CONSISTENCY * consistency_score +
        WEIGHT_DISTANCE * distance_score +
        WEIGHT_DIRECTION * direction_score
    )
    
    # Calculate temporal overlap factor (0-1 scale)
    # Linear scaling: 0 frames → 0, MAX_OVERLAP_FRAMES → 1.0
    num_overlap = len(overlap_data)
    temporal_factor = min(num_overlap / MAX_OVERLAP_FRAMES, 1.0)
    
    # Final combined score = base_score × temporal_factor
    final_combined_score = base_combined_score * temporal_factor
    
    return {
        'pair': [tracklet_a['tracklet_id'], tracklet_b['tracklet_id']],
        'color': tracklet_a['color_class'],
        'view_a': tracklet_a['view_type'],
        'view_b': tracklet_b['view_type'],
        'overlap_frames': len(overlap_data),
        'temporal_factor': temporal_factor,
        'movement_score': movement_score,
        'consistency_score': consistency_score,
        'distance_score': distance_score,
        'direction_score': direction_score,
        'base_combined_score': base_combined_score,
        'combined_score': final_combined_score,  # This is now the final score with temporal factor
        'frame_range': [overlap_data[0]['frame'], overlap_data[-1]['frame']]
    }


def find_best_pairs(tracklets, top_n=20):
    """
    Find the best tracklet pairs.
    
    Filters:
    - One must be top view (full-field)
    - One must be side view
    - Both must be same color
    - Must have temporal overlap
    """
    print(f"Searching through {len(tracklets)} tracklets...")
    
    # Separate tracklets by view type
    top_tracklets = [t for t in tracklets if t['view_type'] == 'top']
    side_tracklets = [t for t in tracklets if t['view_type'] == 'side']
    
    print(f"  Top-view tracklets: {len(top_tracklets)}")
    print(f"  Side-view tracklets: {len(side_tracklets)}")
    
    # Separate by color
    top_blue = [t for t in top_tracklets if t['color_class'] == 'blue']
    top_red = [t for t in top_tracklets if t['color_class'] == 'red']
    side_blue = [t for t in side_tracklets if t['color_class'] == 'blue']
    side_red = [t for t in side_tracklets if t['color_class'] == 'red']
    
    print(f"\n  Blue: {len(top_blue)} top, {len(side_blue)} side")
    print(f"  Red:  {len(top_red)} top, {len(side_red)} side")
    
    # Evaluate all valid pairs
    results = []
    total_pairs = len(top_blue) * len(side_blue) + len(top_red) * len(side_red)
    print(f"\n  Total possible pairs: {total_pairs}")
    print(f"  Evaluating pairs with minimum {MIN_OVERLAP_FRAMES} frames overlap...")
    
    evaluated = 0
    
    # Blue pairs (top + side)
    for top_t in top_blue:
        for side_t in side_blue:
            result = evaluate_pair(top_t, side_t)
            if result:
                results.append(result)
            evaluated += 1
            if evaluated % 1000 == 0:
                print(f"    Progress: {evaluated}/{total_pairs} pairs evaluated, {len(results)} valid overlaps found")
    
    # Red pairs (top + side)
    for top_t in top_red:
        for side_t in side_red:
            result = evaluate_pair(top_t, side_t)
            if result:
                results.append(result)
            evaluated += 1
            if evaluated % 1000 == 0:
                print(f"    Progress: {evaluated}/{total_pairs} pairs evaluated, {len(results)} valid overlaps found")
    
    print(f"\n  ✓ Found {len(results)} valid pairs with temporal overlap")
    
    # Sort by combined score
    results.sort(key=lambda x: x['combined_score'], reverse=True)
    
    return results[:top_n]


def print_results(results):
    """Print the top results in a formatted table."""
    print("\n" + "="*150)
    print("TOP TRACKLET PAIR MATCHES")
    print("="*150)
    print(f"\nFilters Applied:")
    print(f"  • One top-view (full-field) + One side-view")
    print(f"  • Same color alliance")
    print(f"  • Minimum {MIN_OVERLAP_FRAMES} frames temporal overlap")
    print(f"\nWeights: Movement={WEIGHT_MOVEMENT:.2f}, Consistency={WEIGHT_CONSISTENCY:.2f}, Distance={WEIGHT_DISTANCE:.2f}, Direction={WEIGHT_DIRECTION:.2f}")
    print(f"Temporal Scaling: 0-{MAX_OVERLAP_FRAMES} frames → factor 0.0-1.0 (linear)")
    print(f"Final Score = (weighted average of 4 metrics) × temporal_factor")
    print("="*150)
    
    print(f"\n{'Rank':>4} {'Pair':^12} {'Color':^6} {'View':^10} {'Frames':>7} {'Temp':>6} {'Movement':>9} {'Consist':>9} {'Distance':>9} {'Direction':>9} {'Final':>9}")
    print("-" * 150)
    
    for i, result in enumerate(results, 1):
        pair_str = f"{result['pair'][0]}-{result['pair'][1]}"
        color = result['color'][0].upper()  # B or R
        view_str = f"{result['view_a'][0]}{result['view_b'][0]}"  # ts or st
        
        # Color indicators
        mov_icon = "🟢" if result['movement_score'] > 0.7 else "🟡" if result['movement_score'] > 0.4 else "🔴"
        con_icon = "🟢" if result['consistency_score'] > 0.7 else "🟡" if result['consistency_score'] > 0.4 else "🔴"
        dis_icon = "🟢" if result['distance_score'] > 0.7 else "🟡" if result['distance_score'] > 0.4 else "🔴"
        dir_icon = "🟢" if result['direction_score'] > 0.7 else "🟡" if result['direction_score'] > 0.4 else "🔴"
        
        # Temporal factor display (show as percentage)
        temp_factor = result['temporal_factor']
        temp_display = f"{temp_factor:.2f}"
        
        print(f"{i:>4} {pair_str:^12} {color:^6} {view_str:^10} {result['overlap_frames']:>7} {temp_display:>6} "
              f"{result['movement_score']:>8.4f}{mov_icon} "
              f"{result['consistency_score']:>8.4f}{con_icon} "
              f"{result['distance_score']:>8.4f}{dis_icon} "
              f"{result['direction_score']:>8.4f}{dir_icon} "
              f"{result['combined_score']:>8.4f}")
    
    print("-" * 150)
    print("\nScore Indicators: 🟢 High (>0.7)  🟡 Medium (0.4-0.7)  🔴 Low (<0.4)")
    print(f"Temp = Temporal factor (overlap_frames / {MAX_OVERLAP_FRAMES}), capped at 1.0")


def save_results(results, output_file):
    """Save results to a text file."""
    with open(output_file, 'w') as f:
        f.write("BEST TRACKLET PAIR MATCHES\n")
        f.write("="*80 + "\n\n")
        f.write(f"Filters: top-view + side-view, same color, min {MIN_OVERLAP_FRAMES} frames\n")
        f.write(f"Weights: Movement={WEIGHT_MOVEMENT:.2f}, Consistency={WEIGHT_CONSISTENCY:.2f}, "
                f"Distance={WEIGHT_DISTANCE:.2f}, Direction={WEIGHT_DIRECTION:.2f}\n")
        f.write(f"Temporal Scaling: 0-{MAX_OVERLAP_FRAMES} frames → factor 0.0-1.0\n")
        f.write(f"Final Score = (weighted metrics) × temporal_factor\n\n")
        
        for i, result in enumerate(results, 1):
            f.write(f"Rank {i}: Pair {result['pair'][0]}-{result['pair'][1]}\n")
            f.write(f"  Color: {result['color']}\n")
            f.write(f"  Views: {result['view_a']} + {result['view_b']}\n")
            f.write(f"  Overlap: {result['overlap_frames']} frames (frames {result['frame_range'][0]}-{result['frame_range'][1]})\n")
            f.write(f"  Temporal Factor: {result['temporal_factor']:.4f}\n")
            f.write(f"  Movement:    {result['movement_score']:.4f}\n")
            f.write(f"  Consistency: {result['consistency_score']:.4f}\n")
            f.write(f"  Distance:    {result['distance_score']:.4f}\n")
            f.write(f"  Direction:   {result['direction_score']:.4f}\n")
            f.write(f"  Base Score:  {result['base_combined_score']:.4f}\n")
            f.write(f"  FINAL SCORE: {result['combined_score']:.4f}\n\n")


def main():
    """Main function."""
    print("="*130)
    print("BEST TRACKLET PAIR FINDER")
    print("="*130)
    
    # Load tracklets
    print(f"\nLoading tracklets from: {TRACKLETS_FILE}")
    tracklets = load_tracklets(TRACKLETS_FILE)
    print(f"Loaded {len(tracklets)} tracklets")
    
    # Find best pairs
    top_20 = find_best_pairs(tracklets, top_n=100)
    
    # Print results
    print_results(top_20)
    
    # Save to file
    output_file = Path(__file__).parent / "best_pairs_results.txt"
    save_results(top_20, output_file)
    print(f"\n✓ Results saved to {output_file}")
    
    # Print summary statistics
    if top_20:
        scores = [r['combined_score'] for r in top_20]
        print(f"\n📊 Top 20 Statistics:")
        print(f"  Best Score:  {max(scores):.4f}")
        print(f"  Worst Score: {min(scores):.4f}")
        print(f"  Mean Score:  {np.mean(scores):.4f}")
        print(f"  Median:      {np.median(scores):.4f}")


if __name__ == "__main__":
    main()

