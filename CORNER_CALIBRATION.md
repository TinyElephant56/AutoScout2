# Corner Calibration Guide

## Overview

The corner calibration tool allows you to interactively define the perspective transform corners for any FRC event. This is necessary when adding support for a new event's video format.

## Features

### 1. Corner Visualization (Purple Dots)
All detection visualizations now show corner points as **small purple dots**:
- **Video view**: Shows where camera corners are defined in the match video
- **Field view**: Shows where those corners map to on the top-down field

This helps verify that your perspective transform is correctly configured.

### 2. Interactive Corner Calibration
The `--corners` command launches an interactive tool for defining corners:
```bash
python cli.py --corners --key 2025cave_qm2
```

## Using the Corner Calibration Tool

### Step 1: Download a Match
First, you need a match video from the event you want to calibrate:
```bash
python cli.py --get-match --key 2025cave_qm2
```

### Step 2: Launch Calibration Tool
```bash
python cli.py --corners --key 2025cave_qm2
```

### Step 3: Mark Corners

The tool will guide you through marking corners for three camera views:

#### Full Field View (4 corners)
1. Click **TOP-LEFT** corner
2. Click **TOP-RIGHT** corner  
3. Click **BOTTOM-RIGHT** corner
4. Click **BOTTOM-LEFT** corner
5. Press **ENTER** to confirm

#### Left Side View (4 corners)
1. Click **TOP-LEFT** corner
2. Click **TOP-RIGHT** corner
3. Click **BOTTOM-RIGHT** corner
4. Click **BOTTOM-LEFT** corner
5. Press **ENTER** to confirm

#### Right Side View (4 corners)
1. Click **TOP-LEFT** corner
2. Click **TOP-RIGHT** corner
3. Click **BOTTOM-RIGHT** corner
4. Click **BOTTOM-LEFT** corner
5. Press **ENTER** to confirm

### Step 4: Configuration Saved!
The tool automatically saves the configuration to:
```
data/events/{event_key}.json
```

## Controls

| Key            | Action                                    |
| -------------- | ----------------------------------------- |
| **Left Click** | Mark corner point                         |
| **U**          | Undo last corner                          |
| **ENTER**      | Confirm current view (need all 4 corners) |
| **ESC**        | Cancel calibration                        |

## Visual Feedback

As you click corners, the tool shows:
- ✅ **Green circles** at each marked corner
- ✅ **Corner numbers** (1-4) next to each point
- ✅ **Green lines** connecting corners
- ✅ **Instructions** for current step
- ✅ **Progress** (e.g., "3/4 corners marked")

## Tips for Accurate Calibration

### Full Field Camera
- Choose corners at the field perimeter
- Avoid areas with visual obstructions
- Pick consistent points (e.g., field tape edges)

### Side Cameras
- Mark the same physical field locations as the full field view
- Ensure good visibility in the side view
- Be precise - accuracy affects tracking quality

### General Tips
- Use frame at 8 seconds (automatically loaded)
- Zoom in if needed (window is resizable)
- Press 'U' to undo mistakes
- Order matters: top-left → top-right → bottom-right → bottom-left

## Output File Format

The calibration creates a JSON file like:
```json
{
    "fullframecorners": [
        [470, 344],
        [1532, 354],
        [1577, 450],
        [487, 439]
    ],
    "leftframecorners": [
        [304, 826],
        [719, 831],
        [699, 992],
        [320, 992]
    ],
    "rightframecorners": [
        [1280, 839],
        [1697, 835],
        [1681, 1000],
        [1300, 1005]
    ]
}
```

## Testing Your Calibration

After calibration, test the perspective transform:

```bash
# Quick test with live view
python cli.py --detections --duration 5 --live --key 2025cave_qm2

# Create video output
python cli.py --detections --duration 5 --video --key 2025cave_qm2
```

### What to Look For

✅ **Purple corner dots** appear at correct locations
✅ **Robot positions** map correctly to field
✅ **Squares** (full field) and **circles** (side views) are properly placed
✅ **No distortion** or warping in mapped positions

## Backup and Recovery

### Automatic Backups
If a configuration file already exists, the tool creates a backup:
```
data/events/{event_key}_backup.json
```

### Manual Recalibration
To recalibrate an event:
1. Run `--corners` command again
2. Tool will backup existing config
3. Follow calibration steps
4. New configuration replaces old one

### Restoring a Backup
```bash
cd data/events/
cp 2025cave_backup.json 2025cave.json
```

## Troubleshooting

### Issue: "Match video not found"
**Solution**: Download the match first with `--get-match`

### Issue: Corners look wrong in visualization
**Solution**: Re-run calibration with `--corners`

### Issue: Tracking is inaccurate
**Solution**: 
- Check that corners are precise
- Ensure corners mark the same physical locations across all views
- Verify frame at 8 seconds has good visibility

### Issue: Cannot see corner points
**Solution**: Purple dots are small (5px radius) - look carefully at marked locations

## Corner Order Diagram

```
  1 -------- 2
  |          |
  |  CAMERA  |
  |   VIEW   |
  |          |
  4 -------- 3
```

Always mark in order: **1** (top-left) → **2** (top-right) → **3** (bottom-right) → **4** (bottom-left)

## Advanced: Field Corners

The tool uses predefined field corner mappings from:
```
data/events/fieldcorners.json
```

This file defines where each camera view maps to on the top-down field. It's typically pre-configured and shouldn't need modification unless the field layout changes.

## Example Workflow

Complete workflow for adding a new event:

```bash
# 1. Download a match
python cli.py --get-match --key 2025txda_qm1

# 2. Calibrate corners
python cli.py --corners --key 2025txda_qm1
# (Click through the interactive tool)

# 3. Test calibration
python cli.py --detections --duration 5 --live --key 2025txda_qm1

# 4. Run full detection with split-screen video
python cli.py --detections --video --key 2025txda_qm1
```

---

**Status**: Corner calibration and visualization fully functional! 🎯

