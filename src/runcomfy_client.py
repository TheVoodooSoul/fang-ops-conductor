"""
RunComfy Client for FANG/OPS MiniMax Conductor
Handles all API calls to RunComfy serverless endpoints
"""

import os
import json
import time
import asyncio
import aiohttp
import requests
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class WorkflowType(Enum):
    """Types of RunComfy workflows"""
    FUN_CONTROL = "fun_control"
    V2V_STYLE = "v2v_style"
    FRAMEPACK_STITCH = "framepack_stitch"

@dataclass
class RunComfyResponse:
    """Response from RunComfy API"""
    status: str
    output_url: Optional[str] = None
    gpu: Optional[str] = None
    runtime_sec: Optional[float] = None
    error: Optional[str] = None
    raw_response: Optional[Dict] = None

class RunComfyClient:
    """Client for RunComfy serverless API calls"""
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        Initialize RunComfy client
        
        Args:
            api_key: RunComfy API key (or from env RUNCOMFY_API_KEY)
            base_url: Base URL for RunComfy API (or from env RUNCOMFY_ENDPOINT)
        """
        self.api_key = api_key or os.getenv('RUNCOMFY_API_KEY')
        self.base_url = base_url or os.getenv('RUNCOMFY_ENDPOINT', 'https://api.runcomfy.com/serverless')
        
        # Deployment IDs (from environment or defaults)
        self.fun_control_id = os.getenv('FUN_CONTROL_DEPLOY_ID', 'fun-control-wan21')
        self.v2v_style_id = os.getenv('V2V_STYLE_DEPLOY_ID', 'v2v-style-wan22')
        self.framepack_id = os.getenv('FRAMEPACK_DEPLOY_ID', 'framepack-stitch')
        
        if not self.api_key:
            logger.warning("No RunComfy API key provided. Using mock mode.")
            self.mock_mode = True
        else:
            self.mock_mode = False
        
        self.session = None
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers with authorization"""
        return {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    async def fun_control(
        self,
        node_id: str,
        duration_sec: int,
        seed: int,
        beat: str,
        actors: List[str],
        pose_frames: List[str],
        canny_ref: str,
        camera: Dict[str, Any],
        resolution: str = "1024x576"
    ) -> RunComfyResponse:
        """
        Call FUN_CONTROL workflow for motion-truth generation
        
        Args:
            node_id: Node identifier
            duration_sec: Duration of the node (1-5 seconds)
            seed: Deterministic seed for generation
            beat: Action beat description
            actors: List of actor IDs
            pose_frames: List of pose frame URLs
            canny_ref: Canny reference URL
            camera: Camera movement dictionary
            resolution: Output resolution
            
        Returns:
            RunComfyResponse with motion-truth video URL
        """
        
        # Build prompt with all required elements
        camera_text = f"{camera.get('type', 'static')}, {camera.get('framing', 'full')}"
        if camera.get('notes'):
            camera_text += f". {camera['notes']}"
        
        prompt = (
            f"Beat: {beat}. "
            f"Camera: {camera_text}. "
            f"Enforce screen direction: A L→R, B R→L. "
            f"Preserve props."
        )
        
        payload = {
            "fps": 24,
            "duration_sec": duration_sec,
            "seed": seed,
            "prompt": prompt,
            "actors": ",".join(actors),
            "pose_frames": pose_frames,
            "canny_ref": canny_ref,
            "resolution": resolution
        }
        
        if self.mock_mode:
            return self._mock_response(WorkflowType.FUN_CONTROL, node_id)
        
        endpoint = f"{self.base_url}/{self.fun_control_id}/run"
        return await self._make_request(endpoint, payload, WorkflowType.FUN_CONTROL)
    
    async def v2v_style(
        self,
        node_id: str,
        video_url: str,
        style_prompt: str,
        seed: int,
        strength: float = 0.7,
        resolution: str = "720p",
        num_inference_steps: int = 27
    ) -> RunComfyResponse:
        """
        Call V2V_STYLE workflow for cinematic styling
        
        Args:
            node_id: Node identifier
            video_url: URL of motion-truth video
            style_prompt: Style pack text/prompt
            seed: Same seed as FUN_CONTROL for consistency
            strength: Style transfer strength (0-1)
            resolution: Output resolution
            num_inference_steps: Number of inference steps
            
        Returns:
            RunComfyResponse with styled video URL
        """
        
        payload = {
            "video_url": video_url,
            "prompt": style_prompt,
            "fps": 24,
            "seed": seed,
            "strength": strength,
            "resolution": resolution,
            "num_inference_steps": num_inference_steps
        }
        
        if self.mock_mode:
            return self._mock_response(WorkflowType.V2V_STYLE, node_id)
        
        endpoint = f"{self.base_url}/{self.v2v_style_id}/run"
        return await self._make_request(endpoint, payload, WorkflowType.V2V_STYLE)
    
    async def framepack_stitch(
        self,
        clips: List[Dict[str, Any]],
        fps: int = 24,
        codec: str = "h264",
        crf: int = 18
    ) -> RunComfyResponse:
        """
        Call FRAMEPACK_STITCH workflow to concatenate clips
        
        Args:
            clips: List of clip dictionaries with URLs and trim info
            fps: Output frame rate
            codec: Video codec
            crf: Constant rate factor for quality
            
        Returns:
            RunComfyResponse with final stitched video URL
        """
        
        payload = {
            "fps": fps,
            "codec": codec,
            "crf": crf,
            "clips": clips
        }
        
        if self.mock_mode:
            return self._mock_response(WorkflowType.FRAMEPACK_STITCH, "final")
        
        endpoint = f"{self.base_url}/{self.framepack_id}/run"
        return await self._make_request(endpoint, payload, WorkflowType.FRAMEPACK_STITCH)
    
    async def _make_request(
        self,
        endpoint: str,
        payload: Dict[str, Any],
        workflow_type: WorkflowType,
        retry_once: bool = True
    ) -> RunComfyResponse:
        """
        Make actual API request to RunComfy
        
        Args:
            endpoint: Full endpoint URL
            payload: Request payload
            workflow_type: Type of workflow being called
            retry_once: Whether to retry once on failure
            
        Returns:
            RunComfyResponse
        """
        
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            start_time = time.time()
            
            async with self.session.post(
                endpoint,
                json=payload,
                headers=self._get_headers(),
                timeout=aiohttp.ClientTimeout(total=300)  # 5 min timeout
            ) as response:
                runtime = time.time() - start_time
                response_data = await response.json()
                
                # Check for HTTP 200 but error in payload
                if response.status == 200:
                    if response_data.get('status') == 'ok':
                        return RunComfyResponse(
                            status='ok',
                            output_url=response_data.get('output_url'),
                            gpu=response_data.get('gpu'),
                            runtime_sec=response_data.get('runtime_sec', runtime),
                            raw_response=response_data
                        )
                    elif retry_once:
                        logger.warning(f"HTTP 200 but error in payload, retrying: {response_data}")
                        await asyncio.sleep(2)
                        return await self._make_request(endpoint, payload, workflow_type, retry_once=False)
                    else:
                        return RunComfyResponse(
                            status='failed',
                            error=f"Payload error: {response_data.get('error', 'Unknown error')}",
                            runtime_sec=runtime,
                            raw_response=response_data
                        )
                else:
                    error_msg = f"HTTP {response.status}: {await response.text()}"
                    if retry_once:
                        logger.warning(f"Request failed, retrying: {error_msg}")
                        await asyncio.sleep(2)
                        return await self._make_request(endpoint, payload, workflow_type, retry_once=False)
                    else:
                        return RunComfyResponse(
                            status='failed',
                            error=error_msg,
                            runtime_sec=runtime
                        )
                        
        except asyncio.TimeoutError:
            return RunComfyResponse(
                status='failed',
                error='Request timeout after 5 minutes'
            )
        except Exception as e:
            logger.error(f"Request failed: {str(e)}")
            if retry_once:
                await asyncio.sleep(2)
                return await self._make_request(endpoint, payload, workflow_type, retry_once=False)
            return RunComfyResponse(
                status='failed',
                error=str(e)
            )
    
    def _mock_response(self, workflow_type: WorkflowType, node_id: str) -> RunComfyResponse:
        """
        Generate mock response for testing
        
        Args:
            workflow_type: Type of workflow
            node_id: Node identifier
            
        Returns:
            Mock RunComfyResponse
        """
        
        if workflow_type == WorkflowType.FUN_CONTROL:
            return RunComfyResponse(
                status='ok',
                output_url=f"https://mock.storage/{node_id}_motion.mp4",
                gpu='A6000',
                runtime_sec=38.5
            )
        elif workflow_type == WorkflowType.V2V_STYLE:
            return RunComfyResponse(
                status='ok',
                output_url=f"https://mock.storage/{node_id}_style.mp4",
                gpu='A6000',
                runtime_sec=55.2
            )
        else:  # FRAMEPACK_STITCH
            return RunComfyResponse(
                status='ok',
                output_url="https://mock.storage/scene_final.mp4",
                gpu='CPU',
                runtime_sec=8.1
            )


# Synchronous wrapper for backward compatibility
class RunComfyClientSync:
    """Synchronous wrapper for RunComfyClient"""
    
    def __init__(self, *args, **kwargs):
        self.client = RunComfyClient(*args, **kwargs)
    
    def fun_control(self, *args, **kwargs) -> RunComfyResponse:
        """Synchronous fun_control call"""
        return asyncio.run(self.client.fun_control(*args, **kwargs))
    
    def v2v_style(self, *args, **kwargs) -> RunComfyResponse:
        """Synchronous v2v_style call"""
        return asyncio.run(self.client.v2v_style(*args, **kwargs))
    
    def framepack_stitch(self, *args, **kwargs) -> RunComfyResponse:
        """Synchronous framepack_stitch call"""
        return asyncio.run(self.client.framepack_stitch(*args, **kwargs))


if __name__ == "__main__":
    # Test the client in mock mode
    import asyncio
    
    async def test_client():
        async with RunComfyClient() as client:
            # Test FUN_CONTROL
            result = await client.fun_control(
                node_id="N1",
                duration_sec=4,
                seed=4211,
                beat="Gladiators clash",
                actors=["@GladiatorA", "@GladiatorB"],
                pose_frames=["url1", "url2", "url3", "url4", "url5", "url6"],
                canny_ref="canny_url",
                camera={"type": "dolly-left", "framing": "waist-up"}
            )
            print(f"FUN_CONTROL: {result}")
            
            # Test V2V_STYLE
            if result.status == 'ok':
                style_result = await client.v2v_style(
                    node_id="N1",
                    video_url=result.output_url,
                    style_prompt="Roman colosseum, gritty, cinematic",
                    seed=4211
                )
                print(f"V2V_STYLE: {style_result}")
    
    asyncio.run(test_client())
