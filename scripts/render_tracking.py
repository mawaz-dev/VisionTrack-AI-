"""Render actual detected tracks onto four synthetic frames; Pillow is optional."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from visiontrack.dataset import WIDTH, HEIGHT, decode_frame
from visiontrack.tracking import track_dataset


def render(directory, destination):
    from PIL import Image, ImageDraw, ImageFont
    result = track_dataset(directory)
    indexes = [0, result["frame_count"] // 3, result["frame_count"] * 2 // 3, result["frame_count"] - 1]
    canvas = Image.new("RGB", (1100, 860), "#11242e")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=18)
    heading = ImageFont.load_default(size=26)
    draw.text((28, 22), "VISIONTRACK AI  |  Synthetic tracking replay", font=heading, fill="#ffffff")
    draw.text((28, 60), "Actual RGB frames + pixel-driven tracking  |  Seed " + str(result["seed"]), font=font, fill="#b9ced5")
    for position, index in enumerate(indexes):
        row = result["frames"][index]
        raw = (Path(directory) / f"frame-{index:04d}.ppm").read_bytes()
        image = Image.frombytes("RGB", (WIDTH, HEIGHT), decode_frame(raw)).resize((512, 320), Image.Resampling.NEAREST)
        layer = ImageDraw.Draw(image)
        x = 4 * result["parameters"]["line_x"]
        for y in range(0, 320, 14):
            layer.line((x, y, x, min(y+7, 319)), fill="#ffffff", width=2)
        for track in row["tracks"]:
            x1, y1, x2, y2 = (coord * 4 for coord in track["box"])
            layer.rectangle((x1, y1, x2-1, y2-1), outline="#ffffff", width=2)
            layer.text((x1+2, y1+3), f"ID {track['track_id']}", font=font, fill="#ffffff", stroke_width=2, stroke_fill="#10212b")
        left, top = 28 + position % 2 * 532, 103 + position // 2 * 367
        canvas.paste(image, (left, top))
        counts = row["cumulative_counts"]
        draw.text((left+8, top+326), f"Frame {index:02d}   L-to-R {counts['left_to_right']}   R-to-L {counts['right_to_left']}",
                  font=font, fill="#ffffff")
    # An exclusive output prevents silently overwriting reviewed evidence.
    with Path(destination).open("xb") as stream:
        canvas.save(stream, format="PNG")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("output")
    args = parser.parse_args()
    render(args.dataset, args.output)


if __name__ == "__main__":
    main()
