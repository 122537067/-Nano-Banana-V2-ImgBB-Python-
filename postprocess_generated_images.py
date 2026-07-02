from __future__ import annotations

import argparse
import json
import math
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SOURCE_NAMES = {
    "front",
    "back",
    "detail",
    "backtexture",
    "texture",
}
EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    "final_output",
    "gemini_output",
    "nanobanana_output",
    "api_batch_workspace",
}


def clamp(value: float, low: int = 0, high: int = 255) -> int:
    return max(low, min(high, int(round(value))))


def is_source_image(path: Path) -> bool:
    return path.stem.lower() in SOURCE_NAMES


def is_generated_image(path: Path) -> bool:
    if path.suffix.lower() not in IMAGE_EXTS:
        return False
    if is_source_image(path):
        return False
    return True


def denim_pixel(rgb: tuple[int, int, int], hsv: tuple[int, int, int]) -> bool:
    r, g, b = rgb
    h, s, v = hsv
    if not (118 <= h <= 188):
        return False
    if s < 28 or v < 24 or v > 248:
        return False
    if b < r + 4:
        return False
    if b < g - 34:
        return False
    return True


def resize_for_stats(image: Image.Image, max_side: int = 900) -> Image.Image:
    w, h = image.size
    largest = max(w, h)
    if largest <= max_side:
        return image.copy()
    scale = max_side / largest
    return image.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)


def denim_mean(paths: list[Path]) -> tuple[tuple[float, float, float] | None, int]:
    total = [0, 0, 0]
    count = 0
    for path in paths:
        with Image.open(path) as raw:
            image = resize_for_stats(raw.convert("RGB"))
        hsv = image.convert("HSV")
        for rgb, hsv_pixel in zip(image.getdata(), hsv.getdata()):
            if denim_pixel(rgb, hsv_pixel):
                total[0] += rgb[0]
                total[1] += rgb[1]
                total[2] += rgb[2]
                count += 1
    if count == 0:
        return None, 0
    return (total[0] / count, total[1] / count, total[2] / count), count


def correct_denim_color(
    image: Image.Image,
    target_mean: tuple[float, float, float] | None,
    strength: float,
) -> tuple[Image.Image, dict]:
    image = image.convert("RGB")
    if target_mean is None or strength <= 0:
        return image, {"status": "skipped", "reason": "no target color"}

    small_mean, small_count = denim_mean_from_image(image)
    if small_mean is None or small_count < 800:
        return image, {"status": "skipped", "reason": "not enough denim pixels", "mask_pixels": small_count}

    shift = [target_mean[i] - small_mean[i] for i in range(3)]
    shift = [max(-48, min(48, value)) for value in shift]

    hsv = image.convert("HSV")
    new_pixels = []
    changed = 0
    for rgb, hsv_pixel in zip(image.getdata(), hsv.getdata()):
        if denim_pixel(rgb, hsv_pixel):
            s = hsv_pixel[1] / 255
            v = hsv_pixel[2] / 255
            local_strength = strength * (0.65 + 0.35 * s)
            if v > 0.88:
                local_strength *= 0.65
            r, g, b = rgb
            new_pixels.append((
                clamp(r + shift[0] * local_strength),
                clamp(g + shift[1] * local_strength),
                clamp(b + shift[2] * local_strength),
            ))
            changed += 1
        else:
            new_pixels.append(rgb)

    corrected = Image.new("RGB", image.size)
    corrected.putdata(new_pixels)
    return corrected, {
        "status": "ok",
        "target_mean": [round(x, 2) for x in target_mean],
        "generated_mean": [round(x, 2) for x in small_mean],
        "applied_shift": [round(x * strength, 2) for x in shift],
        "mask_pixels": changed,
    }


def left_back_denim_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    image = image.convert("RGB")
    hsv = image.convert("HSV")
    w, h = image.size
    x_limit = int(w * 0.53)
    y_start = int(h * 0.25)
    min_x, min_y = w, h
    max_x, max_y = -1, -1

    for index, (rgb, hsv_pixel) in enumerate(zip(image.getdata(), hsv.getdata())):
        y = index // w
        if y < y_start:
            continue
        x = index - y * w
        if x >= x_limit:
            continue
        if denim_pixel(rgb, hsv_pixel):
            min_x = min(min_x, x)
            min_y = min(min_y, y)
            max_x = max(max_x, x)
            max_y = max(max_y, y)

    if max_x < min_x or max_y < min_y:
        return None
    if (max_x - min_x) < w * 0.12 or (max_y - min_y) < h * 0.18:
        return None
    return min_x, min_y, max_x + 1, max_y + 1


def denim_alpha_mask(image: Image.Image, max_alpha: int = 245) -> Image.Image:
    image = image.convert("RGB")
    hsv = image.convert("HSV")
    w, h = image.size
    mask_values = []
    image_data = list(image.getdata())
    hsv_data = list(hsv.getdata())

    for index, (rgb, hsv_pixel) in enumerate(zip(image_data, hsv_data)):
        if not denim_pixel(rgb, hsv_pixel):
            mask_values.append(0)
            continue
        y = index // w
        if h <= 1:
            profile = 1.0
        else:
            profile = math.sin(math.pi * y / (h - 1))
            profile = max(0.0, profile) ** 0.55
        mask_values.append(int(max_alpha * profile))

    mask = Image.new("L", image.size)
    mask.putdata(mask_values)
    return mask.filter(ImageFilter.MinFilter(size=3))


def enhance_back_seat_fit(image: Image.Image, strength: float) -> tuple[Image.Image, dict]:
    image = image.convert("RGB")
    if strength <= 0:
        return image, {"status": "skipped", "reason": "disabled"}

    bbox = left_back_denim_bbox(image)
    if bbox is None:
        return image, {"status": "skipped", "reason": "left back denim bbox not found"}

    w, h = image.size
    x0, y0, x1, y1 = bbox
    denim_w = x1 - x0
    denim_h = y1 - y0
    seat_y0 = max(0, y0 - int(denim_h * 0.035))
    seat_y1 = min(h, y0 + int(denim_h * 0.24))
    seat_x0 = max(0, x0 - int(denim_w * 0.10))
    seat_x1 = min(w, x1 + int(denim_w * 0.10))

    crop = image.crop((seat_x0, seat_y0, seat_x1, seat_y1))
    crop_w, crop_h = crop.size
    bounded_strength = max(0.0, min(0.18, strength))
    blended = horizontal_center_expand_warp(crop, bounded_strength)

    result = image.copy()
    result.paste(blended, (seat_x0, seat_y0))
    return result, {
        "status": "ok",
        "strength": round(bounded_strength, 3),
        "detected_bbox": [x0, y0, x1, y1],
        "seat_box": [seat_x0, seat_y0, seat_x1, seat_y1],
    }


def horizontal_center_expand_warp(image: Image.Image, strength: float) -> Image.Image:
    if strength <= 0:
        return image
    w, h = image.size
    if w < 20 or h < 20:
        return image

    cols = 24
    rows = 14
    cx = (w - 1) / 2

    def source_point(x: float, y: float) -> tuple[float, float]:
        u = x / max(1, w - 1)
        v = y / max(1, h - 1)
        vertical = math.sin(math.pi * v)
        horizontal = math.sin(math.pi * u)
        vertical = max(0.0, vertical) ** 0.7
        horizontal = max(0.0, horizontal) ** 0.55
        scale = 1.0 + strength * vertical
        move_to_center = 1.0 - (1.0 / scale)
        sx = x + (cx - x) * move_to_center * horizontal
        return sx, y

    mesh = []
    for row in range(rows):
        y0 = round(row * h / rows)
        y1 = round((row + 1) * h / rows)
        for col in range(cols):
            x0 = round(col * w / cols)
            x1 = round((col + 1) * w / cols)
            ul = source_point(x0, y0)
            ur = source_point(x1, y0)
            lr = source_point(x1, y1)
            ll = source_point(x0, y1)
            mesh.append(((x0, y0, x1, y1), (*ul, *ll, *lr, *ur)))

    return image.transform(image.size, Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)


def denim_mean_from_image(image: Image.Image) -> tuple[tuple[float, float, float] | None, int]:
    stat_image = resize_for_stats(image.convert("RGB"))
    hsv = stat_image.convert("HSV")
    total = [0, 0, 0]
    count = 0
    for rgb, hsv_pixel in zip(stat_image.getdata(), hsv.getdata()):
        if denim_pixel(rgb, hsv_pixel):
            total[0] += rgb[0]
            total[1] += rgb[1]
            total[2] += rgb[2]
            count += 1
    if count == 0:
        return None, 0
    return (total[0] / count, total[1] / count, total[2] / count), count


def find_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for font_path in (
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\Arial.ttf"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
    ):
        if font_path.exists():
            try:
                return ImageFont.truetype(str(font_path), font_size)
            except OSError:
                pass
    return ImageFont.load_default()


def add_sku_watermark(image: Image.Image, sku: str) -> Image.Image:
    image = image.convert("RGBA")
    overlay = Image.new("RGBA", image.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay)
    font = find_font(max(26, int(image.width * 0.036)))
    bbox = draw.textbbox((0, 0), sku, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (image.width - text_w) // 2
    y = int(image.height * 0.035)
    pad = max(6, int(image.width * 0.006))
    draw.rounded_rectangle(
        (x - pad, y - pad, x + text_w + pad, y + text_h + pad),
        radius=max(3, pad // 2),
        fill=(255, 255, 255, 145),
    )
    draw.text((x, y), sku, fill=(39, 126, 210, 255), font=font)
    return Image.alpha_composite(image, overlay).convert("RGB")


def source_paths_for_sku(sku_dir: Path) -> list[Path]:
    paths = []
    for name in ("front", "back", "detail", "backtexture", "texture"):
        for ext in IMAGE_EXTS:
            path = sku_dir / f"{name}{ext}"
            if path.exists():
                paths.append(path)
    return paths


def generated_paths_for_sku(sku_dir: Path) -> list[Path]:
    return sorted(
        [path for path in sku_dir.iterdir() if path.is_file() and is_generated_image(path)],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )


def unique_output_path(out_dir: Path, sku: str, index: int) -> Path:
    if index == 0:
        return out_dir / f"{sku}.png"
    return out_dir / f"{sku}_{index + 1}.png"


def write_log(log_path: Path, record: dict) -> None:
    record = {"time": datetime.now().isoformat(timespec="seconds"), **record}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Add SKU watermark and denim color correction to Gemini images.")
    parser.add_argument("--root", default=".", help="Root folder whose subfolders are style numbers.")
    parser.add_argument("--out", default="final_output", help="Output folder.")
    parser.add_argument("--strength", type=float, default=0.75, help="Denim color correction strength, 0 to disable.")
    parser.add_argument("--seat-strength", type=float, default=0.06, help="Back-view seat/hip fit enhancement strength, 0 to disable.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output files.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "postprocess_log.jsonl"

    sku_dirs = [
        path for path in sorted(root.iterdir(), key=lambda p: p.name)
        if path.is_dir() and not path.name.startswith(".") and path.name not in EXCLUDED_DIRS
    ]

    ok = 0
    skipped = 0
    for sku_dir in sku_dirs:
        sku = sku_dir.name
        generated = generated_paths_for_sku(sku_dir)
        if not generated:
            print(f"skip {sku}: no generated image")
            skipped += 1
            continue

        source_paths = source_paths_for_sku(sku_dir)
        target_mean, target_count = denim_mean(source_paths)
        for index, generated_path in enumerate(generated):
            out_path = unique_output_path(out_dir, sku, index)
            if out_path.exists() and not args.overwrite:
                print(f"skip existing {out_path.name}")
                skipped += 1
                continue

            with Image.open(generated_path) as raw:
                image = raw.convert("RGB")
            corrected, color_report = correct_denim_color(image, target_mean, args.strength)
            fitted, fit_report = enhance_back_seat_fit(corrected, args.seat_strength)
            watermarked = add_sku_watermark(fitted, sku)
            watermarked.save(out_path)

            print(f"saved {out_path}")
            write_log(log_path, {
                "sku": sku,
                "input": str(generated_path),
                "output": str(out_path),
                "source_images": [path.name for path in source_paths],
                "target_mask_pixels": target_count,
                "color": color_report,
                "seat_fit": fit_report,
            })
            ok += 1

    print(f"Done. ok={ok}, skipped={skipped}, output={out_dir}")


if __name__ == "__main__":
    main()
