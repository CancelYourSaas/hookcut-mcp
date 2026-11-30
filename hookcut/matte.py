"""Speaker matte: RobustVideoMatting (ONNX, CPU) -> grayscale mp4 that lines up frame for frame with the clip.

The model is GPL-3.0 (https://github.com/PeterL1n/RobustVideoMatting). It is downloaded on first use into
$HOOKCUT_HOME/models, or reused from editing-skills/kit/models when the kit already fetched it; it is not bundled.
Needs onnxruntime (pip install onnxruntime).
"""

import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

from .media import HOME

URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_{}_fp32.onnx"
KIT_MODELS = Path(__file__).resolve().parent.parent / "editing-skills" / "kit" / "models"


def model_path(name: str) -> Path:
    for d in (KIT_MODELS, HOME / "models"):
        if (d / f"rvm_{name}_fp32.onnx").exists():
            return d / f"rvm_{name}_fp32.onnx"
    p = HOME / "models" / f"rvm_{name}_fp32.onnx"
    p.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(URL.format(name), p.with_suffix(".part"))
    p.with_suffix(".part").rename(p)
    return p


def make(clip: Path, out: Path, w: int, h: int, fps: float, model: str = "mobilenetv3", ratio: float = 0.25) -> None:
    """Matte every frame of `clip` (w x h) into `out` (gray, h264 crf 10)."""
    try:
        import onnxruntime as ort
    except ImportError as e:
        raise RuntimeError("Cut-out effects need onnxruntime: pip install onnxruntime") from e
    so = ort.SessionOptions()
    so.intra_op_num_threads = os.cpu_count() or 4
    sess = ort.InferenceSession(str(model_path(model)), so, providers=["CPUExecutionProvider"])
    rec = [np.zeros([1, 1, 1, 1], np.float32)] * 4
    dr = np.array([ratio], np.float32)
    dec = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(clip), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                            "-r", f"{fps:.6f}", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10",
                            "-pix_fmt", "gray", str(out)], stdin=subprocess.PIPE)
    size = w * h * 3
    try:
        while len(buf := dec.stdout.read(size)) == size:
            src = (np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32) / 255).transpose(2, 0, 1)[None]
            _, pha, *rec = sess.run(None, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3],
                                           "downsample_ratio": dr})
            enc.stdin.write((np.clip(pha[0, 0], 0, 1) * 255).astype(np.uint8).tobytes())
    finally:
        enc.stdin.close()
        dec.stdout.close()
        enc.wait()
        dec.wait()
    if enc.returncode:
        raise RuntimeError("ffmpeg could not write the matte")
