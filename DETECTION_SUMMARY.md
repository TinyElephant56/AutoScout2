# AutoScout Detection System - Test Summary

## ✅ Successfully Implemented

### Core Features
1. **YOLO Model Integration** (`ventura-best-2.pt`)
   - Two-class detection: `blue` and `red` robots
   - Real-time inference on match videos
   - High accuracy (80%+ confidence on most detections)

2. **Configurable Tracking Duration**
   - Default: 8s to 140s (full match)
   - Custom duration: `--duration N` to track N seconds from start
   - Tested successfully with 5s and 10s durations

3. **Live Visualization** (`--live` flag)
   - Real-time popup window showing detections
   - Color-coded bounding boxes (blue/red)
   - Confidence scores displayed
   - Frame info and detection counts
   - Press 'q' to quit early

4. **Video Output** (`--video` flag)
   - Saves annotated match video as MP4
   - Same visualization as live mode
   - Preserves original video quality and FPS

## Test Results

### Test 1: Basic Detection (10 seconds)
```bash
python cli.py --detections --duration 10 --key 2024cave_qm1
```
- ✅ Processed 300 frames (8s-18s @ 30fps)
- ✅ Detected 3,722 total detections
- ✅ Average: ~12.4 detections per frame
- ✅ JSON output: 930 KB

### Test 2: Video Output (10 seconds)
```bash
python cli.py --detections --duration 10 --video --key 2024cave_qm1 --force
```
- ✅ Created annotated video: 37 MB
- ✅ Bounding boxes correctly drawn
- ✅ Labels with confidence scores displayed

### Test 3: Live + Video (5 seconds)
```bash
python cli.py --detections --duration 5 --live --video --key 2024cave_qm2
```
- ✅ Live window opened successfully
- ✅ Real-time visualization worked
- ✅ Video output: 2.5 MB
- ✅ User could cancel with window close

## File Structure

```
data/
├── detections/
│   ├── 2024cave_qm1/
│   │   ├── detections.json          (930 KB - 300 frames)
│   │   └── 2024cave_qm1_detections.mp4  (37 MB - 10 seconds)
│   └── 2024cave_qm2/
│       └── 2024cave_qm2_detections.mp4  (2.5 MB - 5 seconds)
└── matches/
    ├── 2024cave_qm1/
    │   ├── 2024cave_qm1.mp4
    │   └── 2024cave_qm1_data.json
    └── 2024cave_qm2/
        ├── 2024cave_qm2.mp4
        └── 2024cave_qm2_data.json
```

## Detection JSON Format

```json
{
  "frame": 240,
  "timestamp": 8.0,
  "detections": [
    {
      "bbox": [498.34, 351.29, 619.51, 421.68],
      "confidence": 0.8124,
      "class": "blue",
      "class_id": 0
    },
    {
      "bbox": [363.35, 289.58, 435.79, 334.15],
      "confidence": 0.8124,
      "class": "blue", 
      "class_id": 0
    }
  ]
}
```

## Usage Examples

### Quick Test (First 10 seconds)
```bash
python cli.py --detections --duration 10 --live --video --key 2024cave_qm1
```

### Full Match Detection
```bash
python cli.py --detections --key 2024cave_qm1
```
This will process 8s-140s (132 seconds = 3,960 frames @ 30fps)

### Download and Process Pipeline
```bash
python cli.py --get-match --detections --duration 10 --key 2025cave_qm1
```

## Performance Metrics

- **Processing Speed**: ~10 frames/second (with YOLO inference)
- **Detection Rate**: 9-17 detections per frame (typical)
- **Model Confidence**: 75-95% (most detections above 80%)
- **Video Quality**: Original resolution preserved (1920x1080)

## Command Line Arguments

| Argument       | Type  | Description                                |
| -------------- | ----- | ------------------------------------------ |
| `--detections` | flag  | Run detection pipeline                     |
| `--live`       | flag  | Show live visualization window             |
| `--video`      | flag  | Save annotated video output                |
| `--duration N` | float | Track N seconds from start (default: 132s) |
| `--force`      | flag  | Reprocess even if outputs exist            |
| `--verbose`    | flag  | Enable debug logging                       |

## Next Steps

1. **Tracklet Generation**: Stitch detections into continuous robot tracks
2. **Bumper Number Recognition**: OCR every 20 frames to identify team numbers
3. **Team Matching**: Match detections to teams via TBA API
4. **Analytics**: Heatmaps, cycle counting, defense evaluation

## Notes

- Default tracking window: 8s-140s (avoids pre-match and post-match content)
- The `--duration` flag overrides the end time, starting from 8s
- Live window can be closed early by pressing 'q' or closing the window
- All outputs are cached - use `--force` to regenerate

---

**Status**: Detection system fully functional and tested! 🎉

