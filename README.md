# AutoScout

A computer vision system for FRC that tracks all robots throughout a match using multiple camera angles.

## Features

- **Robot Detection**: Frame-by-frame robot detection using YOLOv8
- **Tracklet Generation**: Stitches detections into continuous robot paths with trajectory smoothing
- **Bumper Number Recognition**: Uses EasyOCR every 20 frames to identify team numbers
- **TBA Integration**: Matches bumper numbers to teams via The Blue Alliance API
- **Advanced Analytics**: 
  - Heatmap generation
  - Cycle count calculation (corner → reef trips)
  - Defense effectiveness evaluation

## Installation

1. Clone the repository:
```bash
cd AutoScout2
```

2. Create and activate conda environment:
```bash
conda create -n AutoScout python=3.10
conda activate AutoScout
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up TBA API key:
   
   The `.env` file has already been created with the API key. You can verify it with:
   ```bash
   cat .env
   ```
   
   The API key will be loaded automatically when running CLI commands.
   
   To get your own API key, visit: https://www.thebluealliance.com/account

## Project Structure

```
AutoScout2/
├── cli.py                      # Main CLI entry point
├── requirements.txt            # Python dependencies
├── README.md                   # This file
├── autoscout/                  # Main package
│   ├── __init__.py
│   ├── match_downloader.py     # Downloads match videos and info
│   ├── detector.py             # Robot detection pipeline
│   ├── tracklets.py            # Tracklet generation and smoothing
│   ├── tba_api.py              # The Blue Alliance API client
│   ├── visualization.py        # Live display and video output
│   └── utils.py                # Common utilities
├── data/                       # Data directory (auto-created)
│   ├── matches/                # Downloaded match videos
│   ├── detections/             # Detection results (JSON)
│   └── tracklets/              # Tracklet results (JSON)
└── models/                     # CV models (auto-created)
```

## Usage

### Calibrate Corners (First Time Setup for New Event)
```bash
# Interactive corner calibration for perspective transform
python cli.py --corners --key 2025cave_qm2
```
Follow the on-screen instructions to mark corners for each camera view.

### Download Match Video and Info
```bash
python cli.py --get-match --key 2025cave_f1m1
```

### Run Robot Detections

Basic detection (JSON output only, full match 8s-140s):
```bash
python cli.py --detections --key 2024cave_qm1
```

Track only first 10 seconds from start (8s-18s):
```bash
python cli.py --detections --duration 10 --key 2024cave_qm1
```

With live progress window (shows real-time detections):
```bash
python cli.py --detections --live --key 2024cave_qm1
```

With output video (bounding boxes overlayed):
```bash
python cli.py --detections --video --key 2024cave_qm1
```

Both live and video (watch and save):
```bash
python cli.py --detections --video --live --duration 10 --key 2024cave_qm1
```

Full match with all options:
```bash
python cli.py --detections --video --live --key 2024cave_qm1
```

### Generate Tracklets

**Distance-Based Tracking** (simple, fast):
```bash
python cli.py --tracklets --key 2025cave_qm2
python cli.py --tracklets --live --key 2025cave_qm2
python cli.py --tracklets --video --key 2025cave_qm2
```

**Kalman Filter Tracking** (smoother, more accurate):
```bash
python cli.py --kalman-tracklets --key 2025cave_qm2
python cli.py --kalman-tracklets --live --key 2025cave_qm2
python cli.py --kalman-tracklets --video --key 2025cave_qm2
```
- 19% longer tracks on average
- Better occlusion handling
- Velocity prediction
- Recommended for production analysis

### Chain Multiple Steps

Download and detect:
```bash
python cli.py --get-match --detections --key 2025cave_f1m1
```

Full pipeline (download, detect, tracklets):
```bash
python cli.py --get-match --detections --tracklets --key 2025cave_f1m1
```

### Additional Options

- `--verbose` or `-v`: Enable verbose logging
- `--force` or `-f`: Force reprocessing even if outputs exist

## Match Key Format

Match keys follow TBA's format: `YEAR + EVENT_CODE + _ + COMP_LEVEL + MATCH_NUMBER`

Examples:
- `2025cave_qm1` - Qualification match 1
- `2025cave_f1m1` - Finals 1, match 1
- `2024cmp_sf2m1` - Semifinals 2, match 1

## Development Status

### ✅ Implemented
- [x] Match video downloading (yt-dlp integration)
- [x] TBA API integration with detailed score breakdowns
- [x] YOLOv8 robot detection (blue/red classification)
- [x] **Perspective transform** (multi-camera to top-down field mapping)
- [x] **Interactive corner calibration** tool
- [x] **Tracklet generation** (distance-based and Kalman filter methods)
- [x] **Kalman filter tracking** (velocity prediction, smoother paths)
- [x] **Active/inactive tracklet visualization** (bright/muted colors)
- [x] Live visualization windows with split-screen (video + field)
- [x] Video output generation (split-screen with tracklets on field)
- [x] Corner visualization (purple dots show calibration points)
- [x] Tracklet path drawing with IDs
- [x] 3-frame timeout for tracklet inactivity
- [x] Configurable tracking duration
- [x] JSON output (detections + tracklets with field coordinates)
- [x] Progress tracking and logging
- [x] ESC key support to exit early

### 🚧 In Progress
- [ ] EasyOCR bumper number recognition
- [ ] Team assignment (match bumpers to teams via TBA)
- [ ] Trajectory smoothing (Kalman filtering)
- [ ] Heatmap generation
- [ ] Cycle counting (corner → reef detection)
- [ ] Defense effectiveness metrics

## Detection Output

The detection system outputs:
- **JSON file**: Frame-by-frame detections with bounding boxes, confidence scores, and class labels
- **Video file** (optional): Annotated match video with colored bounding boxes (blue/red) and confidence scores
- **Live display** (optional): Real-time visualization window during processing

Each detection includes:
- Bounding box coordinates (x1, y1, x2, y2)
- Confidence score (0-1)
- Class (blue or red)
- Center point (bbox midpoint)
- **Field coordinates** (mapped to top-down view)
- **View type** (top/side camera)
- Frame number and timestamp

### Corner Visualization
- **Purple dots** show calibration corner points
- Visible on both video and field views
- Helps verify perspective transform accuracy

## Tracklet Output

The tracklet system generates continuous robot tracks:
- **JSON file**: Complete tracklet data with paths and metadata
- **Video file** (optional): Split-screen visualization with tracklet paths
- **Live display** (optional): Real-time tracklet visualization

Each tracklet includes:
- Unique tracklet ID
- Color class (blue/red)
- Frame numbers where robot was detected
- Number of detections
- Complete field position path
- First/last frame timestamps

### Tracklet Visualization
- **Active tracklets**: Bright colors, thick lines (3px), large circles (10px), ID labels
- **Inactive tracklets**: Muted colors, thin lines (2px), small circles (6px)
- **Path drawing**: Connected line segments showing robot trajectory
- **Statistics**: Frame count, active/total tracklet counts

### Tracklet Algorithm
- **Distance matching**: 50-pixel euclidean distance threshold
- **Color matching**: Only match robots of same alliance
- **Camera separation**: Tracklets only use detections from one camera view
- **Timeout**: 3-frame grace period before marking inactive
- **Auto-creation**: New tracklets for unmatched detections

### Tracklet Shapes
- **Full-field camera tracklets**: Displayed as **squares** ▢
- **Side-view camera tracklets**: Displayed as **circles** ●
- This helps identify which camera captured each tracklet

### Tracking Methods
1. **Distance-Based** (`--tracklets`):
   - Simple euclidean distance matching
   - 50-pixel threshold
   - Fast and transparent
   - Good for exploration

2. **Kalman Filter** (`--kalman-tracklets`):
   - Velocity-based prediction
   - 80-pixel threshold (handles faster movement)
   - Smoother trajectories
   - Better occlusion handling
   - **Recommended for production**
   - Results in 16% fewer, 19% longer tracklets

## License

MIT License

