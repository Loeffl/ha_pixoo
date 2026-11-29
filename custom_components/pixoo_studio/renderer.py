"""Small deterministic RGB pixel renderer; no external fonts."""
from PIL import Image
from pathlib import Path
import os

SIZE = 32

def save_frame(pixels, path):
    if len(pixels) != SIZE * SIZE or any(type(p) is not int or not 0 <= p <= 0xffffff for p in pixels):
        raise ValueError("Expected 1024 RGB integers")
    image = Image.new("RGB", (SIZE, SIZE))
    image.putdata([(p >> 16, (p >> 8) & 255, p & 255) for p in pixels])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    image.save(tmp, format="GIF")
    os.replace(tmp, path)
