"""Turn a demo frame sequence into a GIF (docs-sized, palette-optimised)."""

import argparse
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent


def build(frames_dir: pathlib.Path, out_path: pathlib.Path, width: int, duration: int, colours: int) -> int:
    files = sorted(frames_dir.glob("frame_*.png"))
    if not files:
        print(f"no frames in {frames_dir} (run: python tools/demo.py --headless)")
        return 1

    first = Image.open(files[0])
    ratio = width / first.width
    size = (width, int(first.height * ratio))

    images = []
    for path in files:
        image = Image.open(path).convert("RGB").resize(size, Image.LANCZOS)
        images.append(image.quantize(colors=colours, method=Image.MEDIANCUT, dither=Image.FLOYDSTEINBERG))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        out_path,
        save_all=True,
        append_images=images[1:],
        duration=duration,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"{out_path} frames={len(images)} size={size[0]}x{size[1]} bytes={out_path.stat().st_size:,}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", default="var/demo_frames")
    parser.add_argument("--out", default="docs/images/demo.gif")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--duration", type=int, default=650)
    parser.add_argument("--colours", type=int, default=160)
    args = parser.parse_args(argv)
    return build(pathlib.Path(ROOT / args.frames), ROOT / args.out, args.width, args.duration, args.colours)


if __name__ == "__main__":
    raise SystemExit(main())
