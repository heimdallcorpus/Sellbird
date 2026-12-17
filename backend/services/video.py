"""Video assembly service: ffmpeg-driven walkthrough render."""
from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
from typing import List

RENDER_DIR = os.getenv("RENDER_DIR", "./data/renders")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/uploads")


def ffmpeg_available() -> bool:
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except Exception:
        return False


async def render_walkthrough(
    job_id: int,
    listing_id: int,
    photo_paths: List[str],
    listing_name: str,
    listing_purpose: str,
    tier: str,
    output_filename: str,
) -> str:
    """
    Render a walkthrough video using ffmpeg.
    Returns the absolute output path.
    """
    os.makedirs(RENDER_DIR, exist_ok=True)
    output_path = os.path.abspath(os.path.join(RENDER_DIR, output_filename))

    # Convert photo paths to absolute paths
    abs_photo_paths = [os.path.abspath(p) for p in photo_paths]

    # Build a ffmpeg concat demuxer input with per-photo duration
    duration_per_photo = 2.5
    total_duration = duration_per_photo * len(abs_photo_paths)

    # Create a temp file list for concat demuxer
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        concat_list = f.name
        for p in abs_photo_paths:
            # Escape single quotes, backslashes for ffmpeg concat demuxer
            safe = p.replace("\\", "\\\\").replace("'", "'\\''")
            f.write(f"file '{safe}'\n")
            f.write(f"duration {duration_per_photo}\n")
        # Final entry (no duration needed - concat uses last file's duration implicitly)
        safe_last = abs_photo_paths[-1].replace("\\", "\\\\").replace("'", "'\\''")
        f.write(f"file '{safe_last}'\n")

    # Build filter complex: slow zoom (ken burns) + overlay text
    # Escape single quotes in text for drawtext filter
    safe_name = listing_name.replace("'", "'\\\\''") if listing_name else "Listing"
    safe_purpose = listing_purpose.replace("'", "'\\\\''") if listing_purpose else "listing-page"

    filter_parts = [
        "[0:v]zoompan=z='min(zoom+0.0015,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':",
        f"s=1280x720:d={int(total_duration*30)}:fps=30[v];",
        f"[v]drawtext=text='{safe_name}':fontcolor=white:fontsize=28:x=40:y=h-60:",
        "box=1:boxcolor=black@0.5:boxborderw=5[v2];",
        f"[v2]drawtext=text='{safe_purpose}':fontcolor=white:fontsize=16:x=40:y=h-28:",
        "box=1:boxcolor=black@0.5:boxborderw=5[v3]",
    ]

    if tier == "free":
        filter_parts.append(
            ";[v3]drawtext=text='RIDGEWOOD — FREE PREVIEW':fontcolor=yellow:"
            "fontsize=14:x=w-120:y=40:box=1:boxcolor=black@0.6:boxborderw=2[v4]"
        )
        video_stream = "[v4]"
    else:
        video_stream = "[v3]"

    filter_complex = "".join(filter_parts)

    cmd = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_list,
        "-filter_complex", filter_complex,
        "-map", video_stream,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", "30",
        "-t", str(total_duration),
        "-movflags", "+faststart",
        output_path,
    ]

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    # Cleanup temp concat file
    try:
        os.unlink(concat_list)
    except OSError:
        pass

    if proc.returncode != 0:
        err_text = stderr.decode(errors="ignore")
        raise RuntimeError(f"ffmpeg failed (rc={proc.returncode}): {err_text[-800:]}")

    return output_path
