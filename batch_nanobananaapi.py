from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageFont


BASE_URL = "https://api.nanobananaapi.ai/api/v1"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

LOOKS = [
    "European adult female fashion model, fair natural skin tone, brown wavy hair",
    "European adult female fashion model, light olive natural skin tone, dark blonde hair",
    "European adult female fashion model, fair natural skin tone, chestnut straight hair",
    "European adult female fashion model, light natural skin tone, dark brown soft wavy hair",
    "Latina adult female fashion model, warm medium natural skin tone, dark brown wavy hair",
    "Latina adult female fashion model, tan natural skin tone, black soft wavy hair",
    "Latina adult female fashion model, light brown natural skin tone, chestnut hair",
    "Latina adult female fashion model, golden olive natural skin tone, long dark hair",
]

TOP_COLORS = ["white", "black"]

POSES = [
    "back view: relaxed stance with the right hand on the waist and the left arm down; front view: one knee slightly bent, left hand in pocket, right arm relaxed",
    "back view: slight contrapposto with both arms relaxed; front view: weight on the left leg, right hand on waist, left arm relaxed",
    "back view: feet shoulder-width apart, head slightly turned, one hand lightly touching the waistband; front view: straight catalog stance with one hand in pocket",
    "back view: soft S-curve stance with the left hand on hip; front view: relaxed stance with both arms down and one foot slightly forward",
    "back view: natural walking-step stance while still showing the full back of the jeans; front view: one foot forward, one hand resting at the side seam",
    "back view: one hand resting near the back pocket, other arm relaxed; front view: both hands relaxed, hips slightly angled toward camera",
    "back view: upright stance with hands lightly at the side seams; front view: left hand on hip, right hand relaxed, feet slightly apart",
    "back view: relaxed stance with one heel lifted slightly; front view: right hand in pocket, left hand relaxed, shoulders square to camera",
    "back view: hips angled slightly left with arms down; front view: gentle step-forward pose, both hands away from the waistband",
    "back view: centered catalog stance with left hand on waist; front view: slight lean to one side, one hand touching the side seam",
    "back view: natural model stance with elbows relaxed and feet apart; front view: one hand on waist, one arm crossing lightly below the ribs without covering the jeans",
    "back view: straight full-back pose with one hand relaxed behind the thigh; front view: soft contrapposto, both arms clear of the waistband",
]


def resolve_api_key(args: argparse.Namespace) -> str:
    if args.api_key:
        return args.api_key.strip()

    value = os.environ.get("NANOBANANA_API_KEY")
    if value:
        return value.strip()

    key_file = Path(args.api_key_file)
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()

    raise SystemExit(
        "Missing NanoBanana API key. Set NANOBANANA_API_KEY, pass --api-key, "
        "or put the key in nanobanana_api_key.txt."
    )


def headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def request_json(method: str, url: str, api_key: str, **kwargs) -> dict[str, Any]:
    response = requests.request(method, url, headers=headers(api_key), timeout=60, **kwargs)
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"Non-JSON response {response.status_code}: {response.text[:500]}") from exc

    if response.status_code >= 400 or payload.get("code") not in (None, 200):
        raise RuntimeError(f"API error {response.status_code}: {json.dumps(payload, ensure_ascii=False)[:1000]}")
    return payload


def check_credits(api_key: str) -> int:
    payload = request_json("GET", f"{BASE_URL}/common/credit", api_key)
    return int(payload.get("data", 0))


def image_sort_key(path: Path) -> tuple[int, str]:
    name = path.stem.lower()
    if any(word in name for word in ("front", "zheng", "qian")):
        return (0, name)
    if any(word in name for word in ("back", "hou")):
        return (1, name)
    if any(word in name for word in ("texture", "detail", "xijie")):
        return (2, name)
    return (3, name)


def list_sku_dirs(root: Path, only_sku: str | None) -> list[Path]:
    ignored = {"gemini_output", "nanobanana_output", "final_output", "__pycache__"}
    sku_dirs = [path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")]
    sku_dirs = [path for path in sku_dirs if path.name not in ignored]
    if only_sku:
        wanted = {item.strip() for item in only_sku.split(",") if item.strip()}
        sku_dirs = [path for path in sku_dirs if path.name in wanted]
    return sorted(sku_dirs, key=lambda path: path.name)


def list_product_images(sku_dir: Path, max_images: int) -> list[Path]:
    allowed_names = ("front", "back", "detail", "texture", "zheng", "qian", "hou", "xijie")
    images = [
        path
        for path in sku_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTS
        and any(name in path.stem.lower() for name in allowed_names)
    ]
    return sorted(images, key=image_sort_key)[:max_images]


def load_url_map(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"URL map file does not exist: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def urls_from_base(sku: str, image_paths: list[Path], base_image_url: str) -> list[str]:
    base = base_image_url.rstrip("/")
    return [f"{base}/{quote(sku)}/{quote(path.name)}" for path in image_paths]


def urls_for_sku(sku: str, image_paths: list[Path], url_map: dict[str, Any]) -> list[str]:
    entry = url_map.get(sku)
    if entry is None:
        raise RuntimeError(f"Missing URL map entry for {sku}")

    if isinstance(entry, list):
        urls = [str(url).strip() for url in entry if str(url).strip()]
    elif isinstance(entry, dict):
        urls = []
        for path in image_paths:
            value = entry.get(path.name) or entry.get(path.stem)
            if value:
                urls.append(str(value).strip())
    else:
        raise RuntimeError(f"URL map entry for {sku} must be an object or array")

    if not urls:
        raise RuntimeError(f"No image URLs found for {sku}")
    if any(not url.lower().startswith(("http://", "https://")) for url in urls):
        raise RuntimeError(f"All image URLs for {sku} must start with http:// or https://")
    return urls


def build_prompt(sku: str, look: str, pose: str, top_color: str) -> str:
    return f"""
You are creating an e-commerce fashion product image for jeans style {sku}.

Do not use a model template image. Generate the model, pose, layout, and studio composition directly from this prompt.
Use only the uploaded jeans product images as the source of truth for the garment.

Create one clean studio product image on a pure white background.
Composition: vertical 3:4 catalog image, two full-body views side by side, no crop at the head or shoes.
The back-view model and front-view model must be the same visual scale and body size.
Align both models to the same floor baseline. Keep their shoe soles on the same horizontal line.
Align both models to the same head-height range. Do not make one model taller, shorter, closer, farther away, wider, or narrower than the other.
Keep the spacing balanced: left model centered in the left half, right model centered in the right half.
Show the same synthetic adult female fashion model twice in one image:
left side: back view, full body;
right side: front view, full body.

Model requirement: only use a European or Latina adult female fashion model.
Model description: {look}.
The model must be an adult. The model must not resemble any real celebrity or public figure.
Use this unique pose plan for this style while keeping the garment fully visible: {pose}.

Replace the jeans worn by the model with the exact jeans from the product reference images.
Garment accuracy is more important than beauty or pose.
Do not turn the product into generic straight-leg jeans.
Preserve the jeans accurately: exact silhouette, rise, waist height, hip fit, seat fit, thigh width, knee width, leg opening, taper, flare or wide-leg shape, inseam length, denim color, wash pattern, whiskering, fading, pockets, pocket placement, seams, stitching, button, zipper area, hem, labels, distressing, and all visible details.
The leg shape must match the product photos, including whether it is slim, straight, wide, flared, bootcut, tapered, cropped, or full length.
For the left back view, prioritize the uploaded back product image.
For the right front view, prioritize the uploaded front product image.
Use detail and texture images to preserve close-up fabric, seams, labels, and hardware.

Top: fitted {top_color} cropped camisole or thin-strap tank top, simple and plain.
Shoes: clean white sneakers.
Do not cover the waistband, pockets, button area, or back label.
Do not change the jeans design.
Do not add extra logos, watermarks, text, props, background objects, or distracting shadows.
Do not reserve a large blank area for text. Keep only a small clean area near the top-right corner if naturally possible, but never shrink, move down, crop, or resize either model to create that space.

Photorealistic studio lighting, catalog photography, sharp denim texture, full-length body, equal-size dual-view composition, vertical 3:4 image.
""".strip()


def submit_generation(
    api_key: str,
    prompt: str,
    image_urls: list[str],
    aspect_ratio: str,
    resolution: str,
    output_format: str,
) -> str:
    body = {
        "prompt": prompt,
        "imageUrls": image_urls,
        "aspectRatio": aspect_ratio,
        "resolution": resolution,
        "googleSearch": False,
        "outputFormat": output_format,
    }
    payload = request_json("POST", f"{BASE_URL}/nanobanana/generate-2", api_key, json=body)
    task_id = payload.get("data", {}).get("taskId")
    if not task_id:
        raise RuntimeError(f"No taskId in response: {payload}")
    return str(task_id)


def get_task_info(api_key: str, task_id: str) -> dict[str, Any]:
    return request_json("GET", f"{BASE_URL}/nanobanana/record-info", api_key, params={"taskId": task_id})


def wait_for_result(api_key: str, task_id: str, poll_interval: float, timeout_seconds: int) -> str:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        payload = get_task_info(api_key, task_id)
        data = payload.get("data") or {}
        flag = data.get("successFlag")
        if flag == 1:
            result_url = ((data.get("response") or {}).get("resultImageUrl") or "").strip()
            if not result_url:
                raise RuntimeError(f"Task {task_id} succeeded without resultImageUrl: {payload}")
            return result_url
        if flag in (2, 3):
            raise RuntimeError(f"Task {task_id} failed: {json.dumps(data, ensure_ascii=False)[:1000]}")
        time.sleep(poll_interval)
    raise TimeoutError(f"Timed out waiting for task {task_id}")


def find_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\Arial.ttf"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
    ]
    for path in candidates:
        if path.exists():
            try:
                return ImageFont.truetype(str(path), font_size)
            except OSError:
                pass
    return ImageFont.load_default()


def add_sku_overlay(image: Image.Image, sku: str) -> Image.Image:
    image = image.convert("RGB")
    draw = ImageDraw.Draw(image)
    font = find_font(max(32, int(image.width * 0.06)))
    margin = int(image.width * 0.055)
    bbox = draw.textbbox((0, 0), sku, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = image.width - margin - text_w
    y = margin
    pad = max(10, int(image.width * 0.012))
    draw.rounded_rectangle(
        (x - pad, y - pad, x + text_w + pad, y + text_h + pad),
        radius=max(4, pad // 2),
        fill=(255, 255, 255),
    )
    draw.text((x, y), sku, fill=(39, 126, 210), font=font)
    return image


def download_result(result_url: str, raw_path: Path, final_path: Path, sku: str, sku_overlay: bool) -> None:
    response = requests.get(result_url, timeout=120)
    response.raise_for_status()
    raw_path.write_bytes(response.content)

    with Image.open(BytesIO(response.content)) as image:
        output = add_sku_overlay(image, sku) if sku_overlay else image.convert("RGB")
        output.save(final_path)


def write_log(log_path: Path, record: dict[str, Any]) -> None:
    record = {"time": datetime.now().isoformat(timespec="seconds"), **record}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def is_insufficient_credits(error: Exception) -> bool:
    text = str(error).lower()
    return "insufficient" in text and "credit" in text


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch-generate jeans model catalog images via NanoBananaAPI.ai.")
    parser.add_argument("--root", default=".", help="Root folder whose subfolders are jeans style numbers.")
    parser.add_argument("--url-map", default="nanobanana_image_urls.json", help="JSON map from local product files to public image URLs.")
    parser.add_argument("--base-image-url", default="", help="Base public URL that mirrors the local SKU folders, e.g. https://cdn.example.com/jeans.")
    parser.add_argument("--out", default="nanobanana_output", help="Output folder.")
    parser.add_argument("--api-key", default="", help="NanoBanana API key. Prefer env var or key file for safety.")
    parser.add_argument("--api-key-file", default="nanobanana_api_key.txt", help="Fallback file containing the API key.")
    parser.add_argument("--sku", default="", help="Optional comma-separated style numbers to run.")
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N style folders.")
    parser.add_argument("--max-images", type=int, default=8, help="Max product reference images per style.")
    parser.add_argument("--aspect-ratio", default="3:4", help="Supported by API: e.g. 3:4, 4:5, 1:1, auto.")
    parser.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"], help="Output resolution.")
    parser.add_argument("--output-format", default="png", choices=["png", "jpg"], help="API output format.")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between status checks.")
    parser.add_argument("--timeout", type=int, default=600, help="Seconds to wait for each task.")
    parser.add_argument("--sleep", type=float, default=1.0, help="Seconds to pause between submissions.")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing output files.")
    parser.add_argument("--no-sku-overlay", action="store_true", help="Do not add style number to the downloaded image.")
    parser.add_argument("--check-credits", action="store_true", help="Only check account credits and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned requests without submitting.")
    args = parser.parse_args()

    api_key = "" if args.dry_run else resolve_api_key(args)
    if args.check_credits:
        api_key = resolve_api_key(args)
        credits = check_credits(api_key)
        print(f"Remaining credits: {credits}")
        return

    root = Path(args.root).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "batch_log.jsonl"
    url_map = {} if args.base_image_url else load_url_map(Path(args.url_map))

    sku_dirs = list_sku_dirs(root, args.sku or None)
    if args.limit:
        sku_dirs = sku_dirs[: args.limit]
    if not sku_dirs:
        raise SystemExit("No style folders found.")

    print(f"Root: {root}")
    print(f"Image URL source: {args.base_image_url.rstrip('/') if args.base_image_url else Path(args.url_map).resolve()}")
    print(f"Output: {out_dir}")
    print(f"Styles: {len(sku_dirs)}")

    ok = failed = skipped = 0
    for index, sku_dir in enumerate(sku_dirs, start=1):
        sku = sku_dir.name
        final_path = out_dir / f"{sku}.png"
        raw_path = out_dir / f"{sku}_raw.{args.output_format}"

        if final_path.exists() and not args.overwrite:
            print(f"[{index}/{len(sku_dirs)}] skip existing {sku}")
            skipped += 1
            continue

        image_paths = list_product_images(sku_dir, args.max_images)
        if not image_paths:
            print(f"[{index}/{len(sku_dirs)}] skip no local images {sku}")
            skipped += 1
            continue

        try:
            image_urls = (
                urls_from_base(sku, image_paths, args.base_image_url)
                if args.base_image_url
                else urls_for_sku(sku, image_paths, url_map)
            )
            look = random.choice(LOOKS)
            top_color = random.choice(TOP_COLORS)
            pose = POSES[(index - 1) % len(POSES)]
            prompt = build_prompt(sku, look, pose, top_color)

            print(f"[{index}/{len(sku_dirs)}] {sku}: {len(image_urls)} reference URLs")
            if args.dry_run:
                print(f"    dry-run prompt chars={len(prompt)}")
                print(f"    urls={image_urls}")
                ok += 1
                continue

            task_id = submit_generation(
                api_key=api_key,
                prompt=prompt,
                image_urls=image_urls,
                aspect_ratio=args.aspect_ratio,
                resolution=args.resolution,
                output_format=args.output_format,
            )
            print(f"    task {task_id}")
            result_url = wait_for_result(api_key, task_id, args.poll_interval, args.timeout)
            download_result(result_url, raw_path, final_path, sku, sku_overlay=not args.no_sku_overlay)
            write_log(
                log_path,
                {
                    "sku": sku,
                    "status": "ok",
                    "taskId": task_id,
                    "resultUrl": result_url,
                    "output": str(final_path),
                },
            )
            print(f"    saved {final_path}")
            ok += 1
            if args.sleep:
                time.sleep(args.sleep)
        except Exception as exc:
            failed += 1
            print(f"    failed {sku}: {exc}")
            write_log(log_path, {"sku": sku, "status": "failed", "error": repr(exc)})
            if is_insufficient_credits(exc):
                print("    insufficient credits; stopping batch")
                break

    print(f"Done. ok={ok}, skipped={skipped}, failed={failed}")
    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
