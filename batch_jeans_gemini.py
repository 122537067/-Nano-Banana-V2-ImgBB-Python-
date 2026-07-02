from __future__ import annotations

import argparse
import base64
import json
import os
import random
import sys
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_SKINNY_FIT_SKUS = {"VL510", "VL7216"}
SKINNY_FIT_SKU_FILE = Path("skinny_fit_skus.txt")
DEFAULT_WIDE_LEG_SKUS = {"T222", "TT111"}
WIDE_LEG_SKU_FILE = Path("wide_leg_skus.txt")

LOOKS = [
    "European adult female fashion model, fair natural skin tone, brown wavy hair",
    "European adult female fashion model, light olive natural skin tone, dark blonde hair",
    "European adult female fashion model, fair natural skin tone, chestnut straight hair",
    "European adult female fashion model, light natural skin tone, dark brown soft wavy hair",
]

TOP_STYLES = [
    "white fitted cropped camisole or thin-strap tank top",
    "black fitted cropped camisole or thin-strap tank top",
    "white off-shoulder cropped top with fitted sleeves or lace sleeves",
    "black off-shoulder cropped top with fitted sleeves or lace sleeves",
    "simple dark denim cropped tank top",
    "black sleeveless cropped tank top",
]

POSES = [
    "back view: relaxed stance with hips gently pushed back, natural lower-back arch, right hand on the waist and left arm down; front view: one knee slightly bent, left hand in pocket, right arm relaxed",
    "back view: slight contrapposto with hips subtly popped back and both arms relaxed; front view: weight on the left leg, right hand on waist, left arm relaxed",
    "back view: feet shoulder-width apart, hips gently set back to show the seat fit, head slightly turned, one hand lightly touching the waistband; front view: straight catalog stance with one hand in pocket",
    "back view: soft S-curve stance with a mild hip pop and left hand on hip; front view: relaxed stance with both arms down and one foot slightly forward",
    "back view: natural walking-step stance with hips slightly back while still showing the full back of the jeans; front view: one foot forward, one hand resting at the side seam",
    "back view: one hand resting near the back pocket, hips subtly pushed back, other arm relaxed; front view: both hands relaxed, hips slightly angled toward camera",
    "back view: upright stance with a gentle lower-back arch and hands lightly at the side seams; front view: left hand on hip, right hand relaxed, feet slightly apart",
    "back view: relaxed stance with one heel lifted slightly and hips softly popped back; front view: right hand in pocket, left hand relaxed, shoulders square to camera",
    "back view: hips angled slightly left and gently pushed back with arms down; front view: gentle step-forward pose, both hands away from the waistband",
    "back view: centered catalog stance with a subtle hip pop and left hand on waist; front view: slight lean to one side, one hand touching the side seam",
    "back view: natural model stance with elbows relaxed, feet apart, and hips softly set back; front view: one hand on waist, one arm crossing lightly below the ribs without covering the jeans",
    "back view: straight full-back pose with natural lower-back arch, hips gently pushed back, and one hand relaxed behind the thigh; front view: soft contrapposto, both arms clear of the waistband",
]


def resolve_api_key(args: argparse.Namespace) -> str:
    if args.api_key:
        return args.api_key.strip()

    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.environ.get(name)
        if value:
            return value.strip()

    key_file = Path(args.api_key_file)
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()

    raise SystemExit(
        "Missing Gemini API key. Set GEMINI_API_KEY, pass --api-key, "
        "or put the key in gemini_api_key.txt."
    )


def load_image(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGB")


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
    ignored = {"gemini_output", "nanobanana_output", "final_output", "__pycache__", "api_batch_workspace"}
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
    images = sorted(images, key=image_sort_key)
    return images[:max_images]


@lru_cache(maxsize=1)
def skinny_fit_skus() -> set[str]:
    skus = set(DEFAULT_SKINNY_FIT_SKUS)
    if SKINNY_FIT_SKU_FILE.exists():
        skus.update(
            line.strip().upper()
            for line in SKINNY_FIT_SKU_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    return skus


def skinny_fit_instruction(sku: str) -> str:
    if sku.upper() not in skinny_fit_skus():
        return ""

    return """
Special skinny/narrow-leg fit instruction for this style: the uploaded product is a skinny or narrow-leg jean.
Render it as stretch skinny denim with a second-skin, body-hugging fit from the waist, hips, seat, thigh, knee, calf, and ankle.
Calf fit is critical: from below the knee to the ankle, the denim must hug the calf and lower leg smoothly with almost no horizontal or diagonal wrinkles.
The fabric should look smooth, taut, and elastic on the calves, with clean vertical denim texture and no loose extra cloth.
Allow only tiny natural tension lines at the crotch and behind the knee; avoid visible calf folds, bulky knee wrinkles, ankle bunching, baggy ripples, sagging fabric, or stacked wrinkles above the shoes.
Keep the ankle opening very narrow and close to the ankle, just slightly larger than the ankle itself.
Do not make the legs look like slim-straight jeans. Do not turn it into straight-leg, bootcut, flare, wide-leg, loose, or relaxed-fit jeans.
The final silhouette should clearly read as fitted skinny jeans: smooth hip, snug thigh, slim knee, tight calf, narrow ankle.
""".strip()


def skinny_pose_instruction(sku: str) -> str:
    if sku.upper() not in skinny_fit_skus():
        return ""

    return """
For this skinny/narrow-leg style, override any walking, bent-knee, crossed-leg, or lifted-heel pose that would create calf wrinkles.
Use a calm standing catalog pose: both legs almost straight, knees softly relaxed but not bent, calves vertical, ankles straight, and feet flat or nearly flat.
Keep only a very subtle hip angle; do not use a stepping pose, deep knee bend, twisted calf, crossed ankles, or strong ankle flex.
Both front and back views must show a smooth continuous taper from thigh to knee to calf to narrow ankle.
""".strip()


@lru_cache(maxsize=1)
def wide_leg_skus() -> set[str]:
    skus = set(DEFAULT_WIDE_LEG_SKUS)
    if WIDE_LEG_SKU_FILE.exists():
        skus.update(
            line.strip().upper()
            for line in WIDE_LEG_SKU_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    return skus


def wide_leg_instruction(sku: str) -> str:
    if sku.upper() not in wide_leg_skus():
        return ""

    return """
Special wide-leg fit instruction for this style: the uploaded product has a wide, loose leg silhouette.
Do not narrow the legs into skinny, slim, tapered, or ordinary straight-leg jeans.
Preserve a visibly roomy wide-leg shape from the thigh through the knee to the hem.
The thigh, knee, calf, and leg opening should all look wider than regular straight jeans, with a broad vertical drape and relaxed fabric volume.
The hem opening must be wide and almost as visually broad as the lower leg, not tight around the ankle.
Keep the wide-leg pants hanging straight and clean, with natural vertical folds but no excessive bunching.
If the uploaded product has cropped length, raw/frayed hem, or a visible ankle gap, preserve that exact cropped length and hem finish.
Do not lengthen cropped wide-leg jeans into full-length pants, and do not hide a frayed/raw hem with shoes.
The final silhouette should clearly read as wide-leg jeans: fitted at the waist and hips, roomy from upper thigh to hem, broad leg opening.
""".strip()


def build_prompt(sku: str, look: str, pose: str, top_style: str, use_template: bool = False) -> str:
    reference_line = (
        "Use the first image as a loose layout reference only; use the jeans product images as the source of truth for the garment."
        if use_template
        else "Do not use a model template image. Generate the model, pose, layout, and studio composition directly from this prompt."
    )
    fit_instruction = "\n".join(
        instruction for instruction in (skinny_fit_instruction(sku), wide_leg_instruction(sku)) if instruction
    )
    pose_instruction = skinny_pose_instruction(sku)
    return f"""
You are creating an e-commerce fashion product image for jeans style {sku}.

{reference_line}
Use the jeans product images as the source of truth for the garment.
The product images may include front, back, detail, texture, label, pocket, or wash reference photos.

Create one clean studio product image on a pure white background.
Composition: vertical 3:4 e-commerce catalog image, two full-body views side by side, full body visible from the very top of the hair to the bottom of the shoes.
Use a clean white studio background, soft even lighting, minimal natural shadow, and a polished wholesale jeans catalog look.
Use a zoomed-out safe-frame layout. Do not fill the canvas with the models.
Framing is critical: do not crop the head, forehead, hair, face, shoulders, hands, legs, hems, feet, or shoes.
The complete head and all hair must be inside the frame. Half-head, cropped face, cropped hair, or missing shoes is an invalid result.
Keep each full-body model about 72% to 80% of the image height, with at least 10% clean white margin above the hair and at least 6% clean white margin below the shoes.
Use a true head-to-toe full-length catalog camera distance, not a waist-up, thigh-up, torso crop, close-up, or partial-body composition.
If any body part would touch or leave the image edge, zoom the camera farther out and make both models smaller.
The blank white space around the models is intentional and should remain visible.
The back-view model and front-view model must be the same visual scale and body size.
Align both models to the same floor baseline. Keep their shoe soles on the same horizontal line.
Align both models to the same head-height range with the full head visible. Do not make one model taller, shorter, closer, farther away, wider, or narrower than the other.
Keep the spacing balanced: left model centered in the left half, right model centered in the right half.
Show the same synthetic adult female fashion model twice in one image:
left side: back view, full body;
right side: front view, full body.

Model requirement: only use a European adult female fashion model.
Model description: {look}.
The model must be an adult. The model must not resemble any real celebrity or public figure.
Use tasteful jeans-catalog fashion-model proportions: long legs, high waistline, slim defined waist, fuller hips, rounded fuller seat, natural waist-to-hip curve, toned abdomen, realistic anatomy.
The jeans should look filled out over the hips and seat, with a smooth snug fit at the waist, hips, back rise, upper thighs, and seat.
Avoid a flat or small-looking butt. The seat should look naturally fuller while still realistic and commercial.
Use this unique pose plan for this style while keeping the garment fully visible: {pose}.
{pose_instruction}
For the back view, use a tasteful catalog-fashion hip-pop pose: hips gently pushed back, natural lower-back arch, fuller seat curve visible, jeans fitted smoothly over the hips and seat.
Keep it commercial and non-provocative: no twerking, no squatting, no exaggerated bending, no erotic pose, and no hands covering the back pockets, waistband, or seat details.
The back pose should clearly show the yoke seam, back pockets, waistband, brand label area, seat fit, and hip curve.
The back waistband leather patch must be visible when the product has one.
If the leather patch text is unclear in the compressed reference image, use only "Viney" or "VIN" as the small patch lettering.
Do not invent any other brand name on the leather patch.
The front pose should make the legs look long and straight while keeping the button, zipper, waistband, front pockets, thigh fit, knee shape, and leg opening visible.

Replace the jeans worn by the model with the exact jeans from the product reference images.
Garment accuracy is more important than beauty or pose.
Do not turn the product into generic straight-leg jeans.
Preserve the jeans accurately: exact silhouette, rise, waist height, hip fit, seat fit, thigh width, knee width, leg opening, taper, flare or wide-leg shape, inseam length, denim color, wash pattern, whiskering, fading, pockets, pocket placement, seams, stitching, button, zipper area, hem, labels, distressing, and all visible details.
Preserve the back leather patch position, shape, tan/brown material, stitching, and scale; the lettering should read "Viney" or "VIN" if legible text is needed.
The leg shape must match the product photos, including whether it is slim, straight, wide, flared, bootcut, tapered, cropped, or full length.
{fit_instruction}
For the left back view, prioritize the product back image.
For the right front view, prioritize the product front image when available.
Use detail and texture images to preserve close-up fabric, seams, labels, and hardware.

Top: {top_style}. The top should be fashionable and fitted, but it must stay cropped and must not cover the jeans waistband, back label, front button, zipper, pockets, hip curve, or seat details.
Shoes rule: if the uploaded jeans are flare, bell-bottom, micro-flare, or bootcut, use simple high heels; otherwise use clean white low-top sneakers.
Do not use high heels for ordinary straight-leg, wide-leg, tapered, slim, or cropped jeans unless the leg opening clearly flares outward.
Shoes must be fully visible and must not hide the hem shape.
Do not cover the waistband, pockets, button area, zipper area, back label, back pockets, or seat area.
Do not change the jeans design.
Do not add SKU text, watermarks, props, background objects, extra accessories, or distracting shadows. Do not add any brand text except the small jeans leather patch text "Viney" or "VIN" when appropriate.
Do not reserve a large blank area for text. Keep only a small clean area near the top-right corner if naturally possible, but never shrink, move down, crop, or resize either model to create that space.

Photorealistic studio lighting, commercial jeans catalog photography, sharp denim texture, complete full-length body, uncropped head and shoes, equal-size dual-view composition, vertical 3:4 image.
""".strip()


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


def add_sku_overlay(image: Image.Image, sku: str, output_path: Path) -> None:
    image = image.convert("RGB")
    draw = ImageDraw.Draw(image)
    font = find_font(max(32, int(image.width * 0.06)))
    margin = int(image.width * 0.055)
    bbox = draw.textbbox((0, 0), sku, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = image.width - margin - text_w
    y = margin

    # White patch keeps the SKU readable if the model lands too close to the corner.
    pad = max(10, int(image.width * 0.012))
    draw.rounded_rectangle(
        (x - pad, y - pad, x + text_w + pad, y + text_h + pad),
        radius=max(4, pad // 2),
        fill=(255, 255, 255),
    )
    draw.text((x, y), sku, fill=(39, 126, 210), font=font)
    image.save(output_path)


def write_log(log_path: Path, record: dict) -> None:
    record = {"time": datetime.now().isoformat(timespec="seconds"), **record}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def extract_first_image(response) -> Image.Image | None:
    for part in response.parts or []:
        try:
            image = part.as_image()
        except Exception:
            image = None
        if image is not None:
            return image
    return None


def is_quota_error(error_text: str) -> bool:
    lowered = error_text.lower()
    return "resource_exhausted" in lowered or "quota exceeded" in lowered


def generate_one(
    client: genai.Client,
    model: str,
    template_image: Image.Image | None,
    sku: str,
    product_paths: list[Path],
    image_size: str,
    pose_index: int | None = None,
) -> Image.Image:
    look = random.choice(LOOKS)
    pose = POSES[pose_index % len(POSES)] if pose_index is not None else random.choice(POSES)
    top_style = random.choice(TOP_STYLES)
    prompt = build_prompt(sku, look, pose, top_style, use_template=template_image is not None)
    product_images = [load_image(path) for path in product_paths]

    image_config_kwargs = {
        "aspect_ratio": "3:4",
    }
    if image_size:
        image_config_kwargs["image_size"] = image_size

    contents = [prompt, *product_images]
    if template_image is not None:
        contents = [prompt, template_image, *product_images]

    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
            temperature=0.7,
            image_config=types.ImageConfig(**image_config_kwargs),
        ),
    )
    image = extract_first_image(response)
    if image is None:
        text = getattr(response, "text", "") or ""
        raise RuntimeError(f"Gemini returned no image. Response text: {text[:500]}")
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch-generate jeans model catalog images with Gemini.")
    parser.add_argument("--root", default=".", help="Root folder whose subfolders are jeans style numbers.")
    parser.add_argument("--template", default="", help="Optional layout reference image.")
    parser.add_argument("--out", default="gemini_output", help="Output folder.")
    parser.add_argument("--model", default="gemini-3.1-flash-image-preview", help="Gemini image model.")
    parser.add_argument("--api-key", default="", help="Gemini API key. Prefer env var for safety.")
    parser.add_argument("--api-key-file", default="gemini_api_key.txt", help="Fallback file containing the API key.")
    parser.add_argument("--sku", default="", help="Optional comma-separated style numbers to run.")
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N style folders.")
    parser.add_argument("--max-images", type=int, default=8, help="Max product reference images per style.")
    parser.add_argument("--image-size", default="2K", help="Gemini output image size; use empty string to omit.")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing output files.")
    parser.add_argument("--sleep", type=float, default=1.0, help="Seconds to pause between requests.")
    parser.add_argument("--retries", type=int, default=2, help="Retries per style after the first attempt.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    template_path = Path(args.template) if args.template else None
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "batch_log.jsonl"

    if not root.exists():
        raise SystemExit(f"Root folder does not exist: {root}")
    if template_path is not None and not template_path.exists():
        raise SystemExit(f"Template image does not exist: {template_path}")

    api_key = resolve_api_key(args)
    client = genai.Client(api_key=api_key)
    template_image = load_image(template_path) if template_path is not None else None

    sku_dirs = list_sku_dirs(root, args.sku or None)
    if args.limit:
        sku_dirs = sku_dirs[: args.limit]

    if not sku_dirs:
        raise SystemExit("No style folders found.")

    print(f"Root: {root}")
    print(f"Template: {template_path if template_path is not None else 'not used'}")
    print(f"Output: {out_dir}")
    print(f"Model: {args.model}")
    print(f"Styles: {len(sku_dirs)}")

    ok = 0
    failed = 0
    skipped = 0

    for index, sku_dir in enumerate(sku_dirs, start=1):
        sku = sku_dir.name
        output_path = out_dir / f"{sku}.png"
        if output_path.exists() and not args.overwrite:
            print(f"[{index}/{len(sku_dirs)}] skip existing {sku}")
            skipped += 1
            continue

        product_paths = list_product_images(sku_dir, args.max_images)
        if not product_paths:
            print(f"[{index}/{len(sku_dirs)}] skip no images {sku}")
            write_log(log_path, {"sku": sku, "status": "skipped", "reason": "no images"})
            skipped += 1
            continue

        print(f"[{index}/{len(sku_dirs)}] generating {sku}: {', '.join(path.name for path in product_paths)}")
        last_error = None
        for attempt in range(args.retries + 1):
            try:
                image = generate_one(
                    client=client,
                    model=args.model,
                    template_image=template_image,
                    sku=sku,
                    product_paths=product_paths,
                    image_size=args.image_size,
                    pose_index=index - 1,
                )
                add_sku_overlay(image, sku, output_path)
                write_log(log_path, {"sku": sku, "status": "ok", "output": str(output_path)})
                print(f"    saved {output_path}")
                ok += 1
                last_error = None
                break
            except Exception as exc:
                last_error = repr(exc)
                print(f"    attempt {attempt + 1} failed: {last_error}")
                if is_quota_error(last_error):
                    print("    quota exhausted; stopping retries for this style")
                    break
                if attempt < args.retries:
                    time.sleep(2 + attempt * 3)

        if last_error:
            failed += 1
            write_log(log_path, {"sku": sku, "status": "failed", "error": last_error})

        if args.sleep:
            time.sleep(args.sleep)

    print(f"Done. ok={ok}, skipped={skipped}, failed={failed}")
    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
