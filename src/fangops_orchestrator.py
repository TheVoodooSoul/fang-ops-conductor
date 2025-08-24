"""
FANG/OPS Orchestrator - Main conductor for MiniMax AI Agent Challenge
Processes Scene JSON through FUN_CONTROL → V2V_STYLE → FRAMEPACK pipeline
"""

import json
import asyncio
import logging
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

from scene_validator import SceneValidator, ValidationResult
from runcomfy_client import RunComfyClient, RunComfyResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('FANG/OPS')

@dataclass
class NodeResult:
    """Result from processing a single node"""
    node_id: str
    fun_control_url: Optional[str] = None
    v2v_url: Optional[str] = None
    gpu: Optional[str] = None
    runtime_sec: float = 0
    seed: int = 0
    status: str = "pending"
    error: Optional[str] = None

@dataclass
class RenderLog:
    """Complete render log for a scene"""
    scene_id: str
    total_runtime_sec: float
    num_success: int
    num_failed: int
    nodes: List[NodeResult]
    final_url: Optional[str] = None
    timestamp: str = ""
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        data = asdict(self)
        return json.dumps(data, indent=2)
    
    def save(self, filepath: str):
        """Save render log to file"""
        with open(filepath, 'w') as f:
            f.write(self.to_json())

class FANGOPSOrchestrator:
    """
    FANG/OPS (Fight Action Node Generator / Orchestrated Pipeline System)
    Main orchestrator for processing action scenes
    """
    
    # Style presets (expand as needed)
    STYLE_PRESETS = {
        "roman_grit": "Ancient Roman colosseum, gritty, dusty, cinematic lighting, epic scale, blood and sand",
        "cyberpunk": "Neon-lit cyberpunk city, rain-slicked streets, holographic ads, dark future aesthetic",
        "medieval": "Medieval castle courtyard, stone walls, torchlight, gritty realism, mud and steel",
        "modern": "Contemporary urban setting, realistic lighting, documentary style, handheld camera feel"
    }
    
    def __init__(self, api_key: Optional[str] = None, mock_mode: bool = False):
        """
        Initialize FANG/OPS orchestrator
        
        Args:
            api_key: RunComfy API key
            mock_mode: Use mock responses for testing
        """
        self.validator = SceneValidator()
        self.client = RunComfyClient(api_key=api_key)
        self.client.mock_mode = mock_mode
        self.render_log: Optional[RenderLog] = None
        
        logger.info("🎬 FANG/OPS Orchestrator initialized")
        if mock_mode:
            logger.info("📝 Running in MOCK MODE - no actual API calls")
    
    async def process_scene(self, scene: Dict[str, Any]) -> tuple[str, RenderLog]:
        """
        Main entry point - process complete scene JSON
        
        Args:
            scene: Scene dictionary
            
        Returns:
            Tuple of (final_video_url, render_log)
        """
        start_time = time.time()
        scene_id = scene.get('scene_id', f"scene_{int(time.time())}")
        
        logger.info(f"🎯 Processing scene: {scene_id}")
        
        # Initialize render log
        self.render_log = RenderLog(
            scene_id=scene_id,
            total_runtime_sec=0,
            num_success=0,
            num_failed=0,
            nodes=[],
            timestamp=datetime.now().isoformat()
        )
        
        # Step 1: Validate scene
        validation = self.validator.validate(scene)
        if not validation.is_valid:
            logger.error(f"❌ Scene validation failed: {validation.errors}")
            raise ValueError(f"Invalid scene: {', '.join(validation.errors)}")
        
        if validation.warnings:
            logger.warning(f"⚠️  Validation warnings: {validation.warnings}")
        
        logger.info("✅ Scene validation passed")
        
        # Step 2: Process nodes sequentially
        node_outputs = []
        async with self.client as client:
            for i, node in enumerate(scene['nodes']):
                logger.info(f"📍 Processing node {i+1}/{len(scene['nodes'])}: {node['node_id']}")
                
                node_result = await self._process_node(
                    client, 
                    node, 
                    scene,
                    is_first=(i == 0)
                )
                
                self.render_log.nodes.append(node_result)
                
                if node_result.status == 'success':
                    self.render_log.num_success += 1
                    node_outputs.append({
                        'url': node_result.v2v_url,
                        'trim_head_frames': 0 if i == 0 else scene.get('overlap_frames', 6)
                    })
                else:
                    self.render_log.num_failed += 1
                    logger.error(f"❌ Node {node['node_id']} failed: {node_result.error}")
        
        # Step 3: Stitch all clips
        final_url = None
        if node_outputs:
            logger.info(f"🎬 Stitching {len(node_outputs)} clips...")
            final_url = await self._stitch_clips(node_outputs, scene)
        else:
            logger.error("❌ No successful nodes to stitch")
        
        # Finalize render log
        self.render_log.final_url = final_url
        self.render_log.total_runtime_sec = time.time() - start_time
        
        logger.info(f"✅ Scene processing complete in {self.render_log.total_runtime_sec:.1f}s")
        logger.info(f"📊 Success: {self.render_log.num_success}, Failed: {self.render_log.num_failed}")
        
        return final_url, self.render_log
    
    async def _process_node(
        self,
        client: RunComfyClient,
        node: Dict[str, Any],
        scene: Dict[str, Any],
        is_first: bool = False
    ) -> NodeResult:
        """
        Process a single node through FUN_CONTROL → V2V_STYLE pipeline
        
        Args:
            client: RunComfy client instance
            node: Node dictionary
            scene: Full scene dictionary
            is_first: Whether this is the first node
            
        Returns:
            NodeResult with processing details
        """
        node_id = node['node_id']
        node_start = time.time()
        
        result = NodeResult(
            node_id=node_id,
            seed=node['continuity']['seed']
        )
        
        try:
            # Step 1: FUN_CONTROL (motion-truth)
            logger.info(f"  → Running FUN_CONTROL for {node_id}...")
            
            fun_response = await client.fun_control(
                node_id=node_id,
                duration_sec=node['duration_sec'],
                seed=node['continuity']['seed'],
                beat=node.get('beat', ''),
                actors=node['actors'],
                pose_frames=node['control_refs']['pose_frames'],
                canny_ref=node['control_refs']['canny_ref'],
                camera=node.get('camera', {}),
                resolution=scene.get('resolution', '1024x576')
            )
            
            if fun_response.status != 'ok':
                raise Exception(f"FUN_CONTROL failed: {fun_response.error}")
            
            result.fun_control_url = fun_response.output_url
            result.gpu = fun_response.gpu
            logger.info(f"  ✓ FUN_CONTROL complete: {fun_response.output_url}")
            
            # Step 2: V2V_STYLE (cinematic styling)
            logger.info(f"  → Running V2V_STYLE for {node_id}...")
            
            style_prompt = self._get_style_prompt(scene, node)
            
            v2v_response = await client.v2v_style(
                node_id=node_id,
                video_url=fun_response.output_url,
                style_prompt=style_prompt,
                seed=node['continuity']['seed']  # Same seed for consistency
            )
            
            if v2v_response.status != 'ok':
                raise Exception(f"V2V_STYLE failed: {v2v_response.error}")
            
            result.v2v_url = v2v_response.output_url
            result.status = 'success'
            result.runtime_sec = time.time() - node_start
            
            logger.info(f"  ✓ V2V_STYLE complete: {v2v_response.output_url}")
            logger.info(f"  ✓ Node {node_id} complete in {result.runtime_sec:.1f}s")
            
        except Exception as e:
            result.status = 'failed'
            result.error = str(e)
            result.runtime_sec = time.time() - node_start
            logger.error(f"  ✗ Node {node_id} failed: {str(e)}")
        
        return result
    
    async def _stitch_clips(
        self,
        node_outputs: List[Dict[str, Any]],
        scene: Dict[str, Any]
    ) -> Optional[str]:
        """
        Stitch all node outputs into final video
        
        Args:
            node_outputs: List of node output dictionaries
            scene: Scene dictionary
            
        Returns:
            Final video URL or None if failed
        """
        try:
            async with self.client as client:
                response = await client.framepack_stitch(
                    clips=node_outputs,
                    fps=scene.get('fps', 24),
                    codec='h264',
                    crf=18
                )
                
                if response.status == 'ok':
                    logger.info(f"✅ Stitch complete: {response.output_url}")
                    return response.output_url
                else:
                    logger.error(f"❌ Stitch failed: {response.error}")
                    return None
                    
        except Exception as e:
            logger.error(f"❌ Stitch error: {str(e)}")
            return None
    
    def _get_style_prompt(self, scene: Dict[str, Any], node: Dict[str, Any]) -> str:
        """
        Build style prompt from scene style_pack and continuity requirements
        
        Args:
            scene: Scene dictionary
            node: Node dictionary
            
        Returns:
            Style prompt string
        """
        # Get base style from preset
        style_pack = scene.get('style_pack', 'modern')
        base_style = self.STYLE_PRESETS.get(style_pack, self.STYLE_PRESETS['modern'])
        
        # Add character props and palettes for consistency
        props_text = ""
        if 'characters' in scene:
            for char in scene['characters']:
                if char['id'] in node['actors']:
                    props_text += f"{char['id']}: {char.get('props', '')}, {char.get('palette', '')}. "
        
        # Combine into full prompt
        style_prompt = f"{base_style}. {props_text}Maintain consistent props and colors."
        
        return style_prompt


async def process_scene_file(filepath: str, api_key: Optional[str] = None) -> tuple[str, RenderLog]:
    """
    Convenience function to process a scene from file
    
    Args:
        filepath: Path to scene JSON file
        api_key: RunComfy API key
        
    Returns:
        Tuple of (final_video_url, render_log)
    """
    with open(filepath, 'r') as f:
        scene = json.load(f)
    
    orchestrator = FANGOPSOrchestrator(api_key=api_key)
    return await orchestrator.process_scene(scene)


if __name__ == "__main__":
    # Test with example scene in mock mode
    test_scene = {
        "scene_id": "test_gladiator_fight",
        "fps": 24,
        "resolution": "1024x576",
        "style_pack": "roman_grit",
        "overlap_frames": 6,
        "characters": [
            {"id": "@GladiatorA", "palette": "blue accents", "props": "sword and leather armor"},
            {"id": "@GladiatorB", "palette": "red accents", "props": "mask and trident"}
        ],
        "nodes": [
            {
                "node_id": "N1",
                "duration_sec": 3,
                "beat": "Gladiators enter and face off",
                "actors": ["@GladiatorA", "@GladiatorB"],
                "motion": {
                    "@GladiatorA": "walks forward, raises sword",
                    "@GladiatorB": "circles left, spins trident"
                },
                "camera": {
                    "type": "static",
                    "framing": "wide",
                    "notes": "establishing shot"
                },
                "control_refs": {
                    "pose_frames": ["p1", "p2", "p3", "p4", "p5", "p6"],
                    "canny_ref": "canny1"
                },
                "continuity": {"seed": 4211}
            },
            {
                "node_id": "N2",
                "duration_sec": 4,
                "beat": "First clash - A attacks, B parries",
                "actors": ["@GladiatorA", "@GladiatorB"],
                "motion": {
                    "@GladiatorA": "3-strike combo",
                    "@GladiatorB": "parry, parry, dodge"
                },
                "camera": {
                    "type": "dolly-left",
                    "framing": "medium",
                    "notes": "follow action"
                },
                "control_refs": {
                    "pose_frames": ["p7", "p8", "p9", "p10", "p11", "p12", "p13", "p14"],
                    "canny_ref": "canny2"
                },
                "continuity": {"seed": 4212}
            }
        ]
    }
    
    # Run test
    async def test():
        orchestrator = FANGOPSOrchestrator(mock_mode=True)
        final_url, render_log = await orchestrator.process_scene(test_scene)
        
        print("\n" + "="*50)
        print("RENDER LOG:")
        print(render_log.to_json())
        print("="*50)
        
        if final_url:
            print(f"\n✅ Final video: {final_url}")
        else:
            print("\n❌ No final video produced")
    
    asyncio.run(test())
