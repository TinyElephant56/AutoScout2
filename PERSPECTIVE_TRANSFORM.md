# Perspective Transform Implementation

## ✅ Successfully Implemented

The perspective transform system has been integrated into AutoScout, allowing detections from multiple camera angles to be mapped onto a unified top-down field view.

## Features

### 1. **Multi-Camera Support**
- **Full Field Camera** (Top view): Wide angle showing entire field
- **Left Side Camera**: Left side perspective
- **Right Side Camera**: Right side perspective

Each camera has its own perspective transform matrix that maps coordinates from the video to the top-down field.

### 2. **Automatic Camera Detection**
The system automatically determines which camera a detection is from based on its position in the frame:
- `y < 644`: Full field camera (top)
- `y >= 644 && x < 959`: Left side camera
- `y >= 644 && x >= 959`: Right side camera

### 3. **Split-Screen Visualization**
When using `--live` or `--video` flags, the output shows:
- **Top half**: Original match video with bounding boxes
- **Bottom half**: Top-down field view with robot positions

#### Visual Distinction
- **Squares** (■): Detections from full-field camera
- **Circles** (●): Detections from side cameras
- **Colors**: Blue robots (blue), Red robots (red)

### 4. **Enhanced Detection Data**
Each detection now includes:
```json
{
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.80,
  "class": "blue",
  "class_id": 0,
  "center": [center_x, center_y],          // Center of bounding box
  "field_point": [field_x, field_y],       // Mapped to top-down field
  "view_type": "top"                        // "top" or "side"
}
```

## File Structure

```
AutoScout2/
├── assets/
│   └── field_top_down.png          # Top-down field image
├── data/
│   └── events/
│       ├── 2025cave.json            # Event-specific camera corners
│       └── fieldcorners.json        # Top-down field corners
├── autoscout/
│   ├── detector.py                  # Enhanced with perspective transform
│   └── perspective.py               # NEW: Perspective transform logic
└── .cursorignore                    # Excludes large files from indexing
```

## Usage

### With Live Split-Screen View
```bash
python cli.py --detections --duration 5 --live --key 2025cave_qm2
```
- Shows real-time split-screen with field mapping
- Press **ESC** to exit early

### With Video Output
```bash
python cli.py --detections --duration 5 --video --key 2025cave_qm2
```
- Saves split-screen video to `data/detections/[match_key]/[match_key]_detections.mp4`

### Both Live and Video
```bash
python cli.py --detections --live --video --key 2025cave_qm2
```
- Watch live AND save video simultaneously

## Test Results

**Test Match**: 2025cave_qm2 (5 seconds, 150 frames)

✅ **Perspective Transform Loading**
```
Perspective transformers initialized for event: 2025cave
Perspective transformer loaded for event: 2025cave
```

✅ **Detection Mapping**
- Total detections: 710
- All detections mapped to field coordinates
- View types correctly identified

✅ **Video Output**
- File size: 17 MB (5 seconds split-screen)
- Resolution: 1920x1080 (video) + field scaled to match
- Both views properly aligned

✅ **Live Display**
- Split-screen window opens correctly
- Real-time field mapping visible
- ESC key exits cleanly

## Configuration Files

### Event Corners (`data/events/2025cave.json`)
Defines the corner points for each camera view in the match video:
- `fullframecorners`: [4 points] - Full field camera corners
- `leftframecorners`: [4 points] - Left side camera corners
- `rightframecorners`: [4 points] - Right side camera corners

### Field Corners (`data/events/fieldcorners.json`)
Defines where each camera's view maps to on the top-down field:
- `fullfieldcorners`: [4 points] - Full field mapping
- `leftfieldcorners`: [4 points] - Left side mapping
- `rightfieldcorners`: [4 points] - Right side mapping

## Key Controls

| Key              | Action                             |
| ---------------- | ---------------------------------- |
| **ESC**          | Exit live view and stop processing |
| **Close Window** | Same as ESC                        |

## Technical Details

### Perspective Transform Matrices
Each camera has a 3x3 homography matrix calculated using:
```python
cv2.getPerspectiveTransform(src_corners, dst_corners)
```

### Point Transformation
Robot center points are transformed using:
```python
cv2.perspectiveTransform(point, matrix)
```

### Split-Screen Creation
1. Get fresh copy of field image
2. Draw all detections on field (squares/circles by view type)
3. Scale field to match video width
4. Vertically stack video and field frames
5. Add legend and info text

## Backwards Compatibility

If perspective transform files are not available for an event:
- System logs a warning but continues
- Detections work normally without field coordinates
- No split-screen view (shows video only)

## Next Steps

With perspective transform working, we can now implement:
1. **Tracklet Association**: Link detections across frames using field coordinates
2. **Multi-Camera Fusion**: Combine detections from all three views
3. **Trajectory Smoothing**: Use field coordinates for better path prediction
4. **Analytics**: Heatmaps, position-based metrics, field zones

---

**Status**: Perspective transform fully functional! 🎯

