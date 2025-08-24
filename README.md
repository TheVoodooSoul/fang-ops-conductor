# 🎬 FANG/OPS Conductor

**Fight Action Node Generator / Orchestrated Pipeline System**

MiniMax AI Agent Challenge Submission - A sophisticated conductor for processing action scenes through AI-powered motion and style pipelines.

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd fang-ops-conductor

# Install dependencies
pip install -r requirements.txt
```

### Basic Usage

```bash
# Generate an example scene
python fangops_cli.py example

# Validate a scene
python fangops_cli.py validate example_scene.json

# Process a scene (mock mode for testing)
python fangops_cli.py process example_scene.json --mock

# Process with real API
export RUNCOMFY_API_KEY="your-api-key"
python fangops_cli.py process scene.json
```

## 📋 System Architecture

```
Scene JSON → Validation → Node Processing → Stitching → Final Video
                            ↓
                    For each node:
                    1. FUN_CONTROL (motion-truth)
                    2. V2V_STYLE (cinematic styling)
```

## 🎯 Core Components

### 1. Scene Validator (`src/scene_validator.py`)
- Validates incoming Scene JSON against schema
- Enforces hard rules (FPS=24, duration 1-5s, min 6 pose frames)
- Provides warnings for missing optional fields

### 2. RunComfy Client (`src/runcomfy_client.py`)
- Async HTTP client for RunComfy API calls
- Handles three workflows: FUN_CONTROL, V2V_STYLE, FRAMEPACK_STITCH
- Auto-retry logic with error handling
- Mock mode for testing

### 3. FANG/OPS Orchestrator (`src/fangops_orchestrator.py`)
- Main conductor logic
- Sequential node processing
- Continuity management (seeds, props, palettes)
- Render log generation

### 4. CLI Interface (`fangops_cli.py`)
- User-friendly command-line interface
- Scene validation and processing
- Example generation
- Colored output with progress tracking

## 📝 Scene JSON Structure

```json
{
  "scene_id": "unique_identifier",
  "fps": 24,
  "resolution": "1024x576",
  "style_pack": "roman_grit",
  "overlap_frames": 6,
  "characters": [...],
  "nodes": [
    {
      "node_id": "N1",
      "duration_sec": 3,
      "beat": "Action description",
      "actors": ["@ActorA", "@ActorB"],
      "control_refs": {
        "pose_frames": ["url1", "url2", ...],
        "canny_ref": "canny_url"
      },
      "continuity": {"seed": 4211}
    }
  ]
}
```

## 🔧 Configuration

### Environment Variables

```bash
# Required for production
export RUNCOMFY_API_KEY="your-api-key"

# Optional deployment IDs
export FUN_CONTROL_DEPLOY_ID="fun-control-wan21"
export V2V_STYLE_DEPLOY_ID="v2v-style-wan22"
export FRAMEPACK_DEPLOY_ID="framepack-stitch"
```

### Style Presets

Available style packs:
- `roman_grit` - Ancient Roman colosseum aesthetic
- `cyberpunk` - Neon-lit future city
- `medieval` - Castle courtyard, torchlight
- `modern` - Contemporary urban setting

## 🏗️ Development

### Running Tests

```bash
# Run in mock mode (no API calls)
python fangops_cli.py process test_scene.json --mock --verbose

# Test validator
python -m src.scene_validator

# Test RunComfy client
python -m src.runcomfy_client

# Test orchestrator
python -m src.fangops_orchestrator
```

### Project Structure

```
fang-ops-conductor/
├── fangops_cli.py          # CLI interface
├── requirements.txt        # Python dependencies
├── src/
│   ├── scene_validator.py  # Scene validation
│   ├── runcomfy_client.py  # API client
│   └── fangops_orchestrator.py  # Main conductor
├── data/                   # Sample scenes
├── output/                 # Render logs
└── logs/                   # System logs
```

## 🎬 Workflow Details

### FUN_CONTROL (WAN 2.1)
- Generates motion-truth video from pose frames
- Enforces screen direction (A: L→R, B: R→L)
- Preserves character props

### V2V_STYLE (WAN 2.2)
- Applies cinematic styling to motion video
- Maintains seed for consistency
- Style strength: 0.7, inference steps: 27

### FRAMEPACK_STITCH
- Concatenates all node outputs
- Applies 6-frame head trims (except first node)
- Outputs H.264 at 24fps, CRF 18

## 📊 Output

### Render Log
```json
{
  "scene_id": "test_scene",
  "total_runtime_sec": 245.3,
  "num_success": 4,
  "num_failed": 0,
  "nodes": [...],
  "final_url": "https://storage/final.mp4"
}
```

## 🏆 MiniMax AI Agent Challenge

This system was built for the MiniMax AI Agent Challenge to demonstrate:
- Robust scene validation
- Efficient API orchestration
- Continuity management
- Error resilience
- Clean, modular architecture

## 📄 License

MIT License - See LICENSE file

## 🤝 Contributing

Contributions welcome! Please submit PRs with:
- Clear commit messages
- Updated documentation
- Test coverage

## 📞 Support

For issues or questions:
- Open an issue on GitHub
- Contact the development team

---

**Built with ❤️ for the MiniMax AI Agent Challenge**
