"""
Scene Validator for FANG/OPS MiniMax Conductor
Validates incoming Scene JSON against schema requirements
"""

import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

class ValidationError(Exception):
    """Custom exception for scene validation errors"""
    pass

class FrameRate(Enum):
    FPS_24 = 24
    FPS_30 = 30  # Not used in current spec but available

@dataclass
class ValidationResult:
    """Result of scene validation"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    
    def __str__(self):
        if self.is_valid:
            return "✅ Scene validation passed"
        return f"❌ Scene validation failed: {', '.join(self.errors)}"

class SceneValidator:
    """Validates Scene JSON for FANG/OPS processing"""
    
    MIN_NODE_DURATION = 1
    MAX_NODE_DURATION = 5
    MIN_POSE_FRAMES = 6
    REQUIRED_FPS = 24
    DEFAULT_OVERLAP_FRAMES = 6
    
    def __init__(self):
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def validate(self, scene: Dict[str, Any]) -> ValidationResult:
        """
        Validate complete scene JSON
        
        Args:
            scene: Scene dictionary to validate
            
        Returns:
            ValidationResult with validation status and any errors/warnings
        """
        self.errors = []
        self.warnings = []
        
        # Check required top-level fields
        self._validate_global_properties(scene)
        
        # Validate characters if present
        if 'characters' in scene:
            self._validate_characters(scene['characters'])
        
        # Validate nodes (required)
        if 'nodes' not in scene:
            self.errors.append("Missing required field: 'nodes'")
        else:
            self._validate_nodes(scene['nodes'])
        
        return ValidationResult(
            is_valid=len(self.errors) == 0,
            errors=self.errors,
            warnings=self.warnings
        )
    
    def _validate_global_properties(self, scene: Dict[str, Any]):
        """Validate global scene properties"""
        
        # Check FPS
        if 'fps' not in scene:
            self.errors.append("Missing required field: 'fps'")
        elif scene['fps'] != self.REQUIRED_FPS:
            self.errors.append(f"FPS must be {self.REQUIRED_FPS}, got {scene['fps']}")
        
        # Check resolution
        if 'resolution' not in scene:
            self.errors.append("Missing required field: 'resolution'")
        elif not self._is_valid_resolution(scene['resolution']):
            self.warnings.append(f"Non-standard resolution: {scene['resolution']}")
        
        # Check style_pack
        if 'style_pack' not in scene:
            self.warnings.append("Missing 'style_pack' - will use default styling")
        
        # Check overlap_frames
        if 'overlap_frames' in scene:
            if not isinstance(scene['overlap_frames'], int) or scene['overlap_frames'] < 0:
                self.errors.append(f"Invalid overlap_frames: {scene['overlap_frames']}")
        else:
            self.warnings.append(f"No overlap_frames specified, using default: {self.DEFAULT_OVERLAP_FRAMES}")
    
    def _validate_characters(self, characters: List[Dict[str, Any]]):
        """Validate character definitions"""
        for i, char in enumerate(characters):
            if 'id' not in char:
                self.errors.append(f"Character {i} missing required field: 'id'")
            
            if 'palette' not in char:
                self.warnings.append(f"Character {char.get('id', i)} missing 'palette'")
            
            if 'props' not in char:
                self.warnings.append(f"Character {char.get('id', i)} missing 'props'")
    
    def _validate_nodes(self, nodes: List[Dict[str, Any]]):
        """Validate all nodes in the scene"""
        if not nodes:
            self.errors.append("Scene must have at least one node")
            return
        
        for i, node in enumerate(nodes):
            self._validate_single_node(node, i)
    
    def _validate_single_node(self, node: Dict[str, Any], index: int):
        """Validate a single node"""
        node_id = node.get('node_id', f'node_{index}')
        
        # Check required fields
        required_fields = ['node_id', 'duration_sec', 'actors', 'control_refs', 'continuity']
        for field in required_fields:
            if field not in node:
                self.errors.append(f"Node {node_id} missing required field: '{field}'")
        
        # Validate duration
        if 'duration_sec' in node:
            duration = node['duration_sec']
            if not isinstance(duration, (int, float)):
                self.errors.append(f"Node {node_id}: duration_sec must be a number")
            elif duration < self.MIN_NODE_DURATION or duration > self.MAX_NODE_DURATION:
                self.errors.append(
                    f"Node {node_id}: duration_sec must be between "
                    f"{self.MIN_NODE_DURATION}-{self.MAX_NODE_DURATION} seconds, got {duration}"
                )
        
        # Validate control_refs
        if 'control_refs' in node:
            self._validate_control_refs(node['control_refs'], node_id, node.get('duration_sec', 0))
        
        # Validate continuity
        if 'continuity' in node:
            if 'seed' not in node['continuity']:
                self.errors.append(f"Node {node_id}: continuity missing required 'seed'")
            elif not isinstance(node['continuity']['seed'], int):
                self.errors.append(f"Node {node_id}: continuity.seed must be an integer")
        
        # Validate camera (optional but recommended)
        if 'camera' not in node:
            self.warnings.append(f"Node {node_id}: missing 'camera' definition")
        
        # Validate motion (optional but recommended)
        if 'motion' not in node:
            self.warnings.append(f"Node {node_id}: missing 'motion' choreography")
    
    def _validate_control_refs(self, control_refs: Dict[str, Any], node_id: str, duration: float):
        """Validate control references for a node"""
        
        # Check pose_frames
        if 'pose_frames' not in control_refs:
            self.errors.append(f"Node {node_id}: control_refs missing required 'pose_frames'")
        else:
            pose_frames = control_refs['pose_frames']
            if not isinstance(pose_frames, list):
                self.errors.append(f"Node {node_id}: pose_frames must be a list")
            elif len(pose_frames) < self.MIN_POSE_FRAMES:
                self.errors.append(
                    f"Node {node_id}: requires minimum {self.MIN_POSE_FRAMES} pose_frames, "
                    f"got {len(pose_frames)}"
                )
            else:
                # Check pose cadence (2-3 frames per second)
                expected_min = int(duration * 2)
                expected_max = int(duration * 3)
                if len(pose_frames) < expected_min:
                    self.warnings.append(
                        f"Node {node_id}: low pose cadence. "
                        f"Expected {expected_min}-{expected_max} frames for {duration}s, "
                        f"got {len(pose_frames)}"
                    )
        
        # Check canny_ref
        if 'canny_ref' not in control_refs:
            self.errors.append(f"Node {node_id}: control_refs missing required 'canny_ref'")
        elif not isinstance(control_refs['canny_ref'], str):
            self.errors.append(f"Node {node_id}: canny_ref must be a string URL")
    
    def _is_valid_resolution(self, resolution: str) -> bool:
        """Check if resolution string is valid"""
        common_resolutions = [
            "1920x1080", "1280x720", "1024x576", 
            "720p", "1080p", "4K"
        ]
        return resolution in common_resolutions or 'x' in resolution


def validate_scene_file(filepath: str) -> ValidationResult:
    """
    Convenience function to validate a scene from a file
    
    Args:
        filepath: Path to scene JSON file
        
    Returns:
        ValidationResult
    """
    try:
        with open(filepath, 'r') as f:
            scene = json.load(f)
        
        validator = SceneValidator()
        return validator.validate(scene)
    except json.JSONDecodeError as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Invalid JSON: {str(e)}"],
            warnings=[]
        )
    except Exception as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Error reading file: {str(e)}"],
            warnings=[]
        )


if __name__ == "__main__":
    # Test with example scene
    test_scene = {
        "fps": 24,
        "resolution": "1024x576",
        "style_pack": "roman_grit",
        "overlap_frames": 6,
        "characters": [
            {"id": "@GladiatorA", "palette": "blue", "props": "sword leather"},
            {"id": "@GladiatorB", "palette": "red", "props": "mask trident"}
        ],
        "nodes": [
            {
                "node_id": "N1",
                "duration_sec": 4,
                "actors": ["@GladiatorA", "@GladiatorB"],
                "control_refs": {
                    "pose_frames": ["url1", "url2", "url3", "url4", "url5", "url6", "url7", "url8"],
                    "canny_ref": "canny_url"
                },
                "continuity": {"seed": 4211}
            }
        ]
    }
    
    validator = SceneValidator()
    result = validator.validate(test_scene)
    print(result)
    if result.warnings:
        print("Warnings:", result.warnings)
