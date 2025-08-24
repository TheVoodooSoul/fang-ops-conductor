#!/usr/bin/env python3
"""
FANG/OPS CLI - Command-line interface for MiniMax AI Agent Challenge
Run: python fangops_cli.py process scene.json
"""

import os
import sys
import json
import asyncio
import click
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from fangops_orchestrator import FANGOPSOrchestrator
from scene_validator import SceneValidator

@click.group()
@click.version_option(version='1.0.0', prog_name='FANG/OPS')
def cli():
    """
    🎬 FANG/OPS - Fight Action Node Generator / Orchestrated Pipeline System
    
    MiniMax AI Agent Challenge Conductor for processing action scenes.
    """
    pass

@cli.command()
@click.argument('scene_file', type=click.Path(exists=True))
@click.option('--api-key', envvar='RUNCOMFY_API_KEY', help='RunComfy API key')
@click.option('--mock', is_flag=True, help='Run in mock mode (no API calls)')
@click.option('--output-dir', default='./output', help='Output directory for logs')
@click.option('--verbose', is_flag=True, help='Verbose output')
def process(scene_file, api_key, mock, output_dir, verbose):
    """
    Process a scene JSON file through the FANG/OPS pipeline.
    
    Example:
        fangops_cli process scene.json --mock
    """
    
    # Setup output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    click.echo(click.style("🎬 FANG/OPS Conductor Starting...", fg='cyan', bold=True))
    
    # Load scene
    try:
        with open(scene_file, 'r') as f:
            scene = json.load(f)
        click.echo(f"📄 Loaded scene: {scene.get('scene_id', 'unknown')}")
    except Exception as e:
        click.echo(click.style(f"❌ Failed to load scene: {e}", fg='red'))
        sys.exit(1)
    
    # Run orchestrator
    orchestrator = FANGOPSOrchestrator(api_key=api_key, mock_mode=mock)
    
    if mock:
        click.echo(click.style("📝 Running in MOCK MODE", fg='yellow'))
    
    try:
        # Process scene
        final_url, render_log = asyncio.run(orchestrator.process_scene(scene))
        
        # Save render log
        log_file = output_path / f"render_log_{scene.get('scene_id', 'unknown')}_{int(datetime.now().timestamp())}.json"
        render_log.save(str(log_file))
        
        # Display results
        click.echo("\n" + "="*60)
        click.echo(click.style("✅ PROCESSING COMPLETE", fg='green', bold=True))
        click.echo("="*60)
        
        click.echo(f"📊 Success: {render_log.num_success} | Failed: {render_log.num_failed}")
        click.echo(f"⏱️  Total time: {render_log.total_runtime_sec:.1f}s")
        
        if final_url:
            click.echo(f"🎥 Final video: {click.style(final_url, fg='cyan', underline=True)}")
        else:
            click.echo(click.style("⚠️  No final video produced", fg='yellow'))
        
        click.echo(f"📝 Render log: {log_file}")
        
        # Show node details if verbose
        if verbose:
            click.echo("\n📍 Node Details:")
            for node in render_log.nodes:
                status_color = 'green' if node.status == 'success' else 'red'
                status_icon = '✓' if node.status == 'success' else '✗'
                click.echo(f"  {status_icon} {node.node_id}: {click.style(node.status, fg=status_color)} ({node.runtime_sec:.1f}s)")
                if node.error:
                    click.echo(f"    Error: {node.error}")
        
    except Exception as e:
        click.echo(click.style(f"❌ Processing failed: {e}", fg='red'))
        sys.exit(1)

@cli.command()
@click.argument('scene_file', type=click.Path(exists=True))
def validate(scene_file):
    """
    Validate a scene JSON file against FANG/OPS requirements.
    
    Example:
        fangops_cli validate scene.json
    """
    click.echo("🔍 Validating scene file...")
    
    try:
        with open(scene_file, 'r') as f:
            scene = json.load(f)
        
        validator = SceneValidator()
        result = validator.validate(scene)
        
        if result.is_valid:
            click.echo(click.style("✅ Scene is valid!", fg='green'))
        else:
            click.echo(click.style("❌ Scene validation failed:", fg='red'))
            for error in result.errors:
                click.echo(f"  • {error}")
        
        if result.warnings:
            click.echo(click.style("\n⚠️  Warnings:", fg='yellow'))
            for warning in result.warnings:
                click.echo(f"  • {warning}")
                
    except Exception as e:
        click.echo(click.style(f"❌ Validation error: {e}", fg='red'))
        sys.exit(1)

@cli.command()
def example():
    """
    Generate an example scene JSON file.
    """
    example_scene = {
        "scene_id": "gladiator_battle_001",
        "fps": 24,
        "resolution": "1024x576",
        "style_pack": "roman_grit",
        "overlap_frames": 6,
        "characters": [
            {
                "id": "@GladiatorA",
                "palette": "blue and bronze accents",
                "props": "sword and leather armor"
            },
            {
                "id": "@GladiatorB",
                "palette": "red and gold accents",
                "props": "trident and net"
            }
        ],
        "nodes": [
            {
                "node_id": "N1",
                "duration_sec": 3,
                "beat": "Gladiators enter arena and face off",
                "actors": ["@GladiatorA", "@GladiatorB"],
                "motion": {
                    "@GladiatorA": "walks forward confidently, raises sword",
                    "@GladiatorB": "circles left, spins trident menacingly"
                },
                "camera": {
                    "type": "crane-down",
                    "framing": "wide to medium",
                    "notes": "epic establishing shot"
                },
                "control_refs": {
                    "pose_frames": [
                        "https://storage.example/pose/N1/frame01.png",
                        "https://storage.example/pose/N1/frame02.png",
                        "https://storage.example/pose/N1/frame03.png",
                        "https://storage.example/pose/N1/frame04.png",
                        "https://storage.example/pose/N1/frame05.png",
                        "https://storage.example/pose/N1/frame06.png"
                    ],
                    "canny_ref": "https://storage.example/canny/N1.png"
                },
                "continuity": {"seed": 4211}
            },
            {
                "node_id": "N2",
                "duration_sec": 4,
                "beat": "First clash - A attacks with combo, B defends",
                "actors": ["@GladiatorA", "@GladiatorB"],
                "motion": {
                    "@GladiatorA": "advance with 3-strike sword combo",
                    "@GladiatorB": "parry, parry, acrobatic dodge"
                },
                "camera": {
                    "type": "dolly-left",
                    "framing": "medium",
                    "notes": "follow the action, dust particles"
                },
                "control_refs": {
                    "pose_frames": [
                        "https://storage.example/pose/N2/frame01.png",
                        "https://storage.example/pose/N2/frame02.png",
                        "https://storage.example/pose/N2/frame03.png",
                        "https://storage.example/pose/N2/frame04.png",
                        "https://storage.example/pose/N2/frame05.png",
                        "https://storage.example/pose/N2/frame06.png",
                        "https://storage.example/pose/N2/frame07.png",
                        "https://storage.example/pose/N2/frame08.png"
                    ],
                    "canny_ref": "https://storage.example/canny/N2.png"
                },
                "continuity": {"seed": 4212}
            }
        ]
    }
    
    filename = "example_scene.json"
    with open(filename, 'w') as f:
        json.dump(example_scene, f, indent=2)
    
    click.echo(f"✅ Example scene saved to: {click.style(filename, fg='cyan')}")
    click.echo("\nYou can now run:")
    click.echo(f"  {click.style('python fangops_cli.py validate example_scene.json', fg='yellow')}")
    click.echo(f"  {click.style('python fangops_cli.py process example_scene.json --mock', fg='yellow')}")

if __name__ == '__main__':
    cli()
