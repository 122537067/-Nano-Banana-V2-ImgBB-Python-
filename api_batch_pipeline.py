from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image

import batch_jeans_gemini as gen_script
import batch_nanobananaapi as nb_script
import postprocess_generated_images as post_script
import upload_to_imgbb as imgbb_script


DEFAULT_WORKSPACE = Path("api_batch_workspace")
DEFAULT_INPUT = DEFAULT_WORKSPACE / "01_input_jeans"
DEFAULT_RAW = DEFAULT_WORKSPACE / "02_raw_api_first"
DEFAULT_FINAL = DEFAULT_WORKSPACE / "03_final_color_sku"
DEFAULT_LOGS = DEFAULT_WORKSPACE / "04_logs"
DEFAULT_URL_MAP = DEFAULT_LOGS / "imgbb_image_urls.json"
RAW_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def write_log(log_path: Path, record: dict) -> None:
    record = {"time": datetime.now().isoformat(timespec="seconds"), **record}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def ensure_workspace(paths: list[Path]) -> None:
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def resolve_raw_path(raw_dir: Path, sku: str, output_format: str = "png") -> Path:
    for ext in RAW_EXTS:
        candidate = raw_dir / f"{sku}{ext}"
        if candidate.exists():
            return candidate
    suffix = ".jpg" if output_format.lower() == "jpg" else ".png"
    return raw_dir / f"{sku}{suffix}"


def backup_existing(path: Path, backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"{path.stem}_{stamp}{path.suffix}"
    shutil.copy2(path, backup_path)
    return backup_path


def load_url_map(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_url_map(path: Path, url_map: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(url_map, ensure_ascii=False, indent=2), encoding="utf-8")


def urls_for_product_images(
    sku: str,
    product_paths: list[Path],
    url_map: dict,
    imgbb_api_key: str,
    url_map_path: Path,
    reupload: bool,
    expiration: int | None,
    sleep: float,
    retries: int,
    timeout: int,
) -> list[str]:
    url_map.setdefault(sku, {})
    urls = []
    for image_path in product_paths:
        existing = url_map[sku].get(image_path.name)
        if existing and not reupload:
            urls.append(existing)
            continue

        print(f"    upload ImgBB {sku}/{image_path.name}")
        url = ""
        last_error = None
        for attempt in range(retries + 1):
            try:
                url = imgbb_script.upload_image(imgbb_api_key, image_path, expiration, timeout=timeout)
                break
            except Exception as exc:
                last_error = repr(exc).replace(imgbb_api_key, "[IMGBB_API_KEY]")
                print(f"      upload attempt {attempt + 1} failed: {last_error}")
                if attempt < retries:
                    time.sleep(2 + attempt * 3)
        if not url:
            raise RuntimeError(f"ImgBB upload failed after {retries + 1} attempts for {sku}/{image_path.name}: {last_error}")

        url_map[sku][image_path.name] = url
        save_url_map(url_map_path, url_map)
        urls.append(url)
        if sleep:
            time.sleep(sleep)
    return urls


def postprocess_one(
    sku_dir: Path,
    raw_path: Path,
    final_dir: Path,
    sku: str,
    color_strength: float,
    seat_strength: float,
) -> tuple[Path, dict]:
    source_paths = post_script.source_paths_for_sku(sku_dir)
    target_mean, target_count = post_script.denim_mean(source_paths)

    with Image.open(raw_path) as raw:
        image = raw.convert("RGB")

    corrected, color_report = post_script.correct_denim_color(image, target_mean, color_strength)
    fitted, fit_report = post_script.enhance_back_seat_fit(corrected, seat_strength)
    watermarked = post_script.add_sku_watermark(fitted, sku)

    final_path = final_dir / f"{sku}.png"
    watermarked.save(final_path)
    return final_path, {
        "source_images": [path.name for path in source_paths],
        "target_mask_pixels": target_count,
        "color": color_report,
        "seat_fit": fit_report,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate jeans catalog images with NanoBananaAPI.ai, preserve raw outputs, then color-correct and add SKU."
    )
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="Folder containing SKU subfolders.")
    parser.add_argument("--raw", default=str(DEFAULT_RAW), help="Folder for first raw API images.")
    parser.add_argument("--final", default=str(DEFAULT_FINAL), help="Folder for final processed images.")
    parser.add_argument("--logs", default=str(DEFAULT_LOGS), help="Folder for logs.")
    parser.add_argument("--api-key", default="", help="NanoBananaAPI key. Prefer env var or key file.")
    parser.add_argument("--api-key-file", default="nanobanana_api_key.txt", help="Fallback file containing NanoBananaAPI key.")
    parser.add_argument("--imgbb-api-key", default="", help="ImgBB API key. Prefer env var or key file.")
    parser.add_argument("--imgbb-api-key-file", default="imgbb_api_key.txt", help="Fallback file containing ImgBB API key.")
    parser.add_argument("--url-map", default=str(DEFAULT_URL_MAP), help="Saved ImgBB URL map JSON.")
    parser.add_argument("--reupload-images", action="store_true", help="Re-upload product images to ImgBB even if URL map has them.")
    parser.add_argument("--imgbb-expiration", type=int, default=0, help="ImgBB expiration seconds, 0 means no expiration.")
    parser.add_argument("--imgbb-retries", type=int, default=2, help="Retries for each ImgBB upload after the first attempt.")
    parser.add_argument("--imgbb-timeout", type=int, default=240, help="ImgBB upload timeout in seconds.")
    parser.add_argument("--endpoint", default="v2", choices=["v2", "pro"], help="NanoBanana endpoint: v2 or pro.")
    parser.add_argument("--sku", default="", help="Optional comma-separated style numbers to run.")
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N style folders.")
    parser.add_argument("--max-images", type=int, default=8, help="Max product reference images per style.")
    parser.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"], help="NanoBanana output resolution.")
    parser.add_argument("--aspect-ratio", default="3:4", help="NanoBanana aspect ratio.")
    parser.add_argument("--output-format", default="png", choices=["png", "jpg"], help="NanoBanana output format.")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between task status checks.")
    parser.add_argument("--timeout", type=int, default=600, help="Seconds to wait for each NanoBanana task.")
    parser.add_argument("--sleep", type=float, default=1.0, help="Seconds to pause between API requests.")
    parser.add_argument("--retries", type=int, default=1, help="Retries per style after the first attempt.")
    parser.add_argument("--color-strength", type=float, default=0.75, help="Denim color correction strength.")
    parser.add_argument("--seat-strength", type=float, default=0.06, help="Back-view seat/hip fit enhancement strength.")
    parser.add_argument("--overwrite-api", action="store_true", help="Regenerate raw API image; existing raw is backed up first.")
    parser.add_argument("--postprocess-only", action="store_true", help="Skip API generation and process existing raw images only.")
    parser.add_argument("--check-credits", action="store_true", help="Only check NanoBananaAPI.ai credits and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Validate folders, upload cache, and prompt selection without API calls.")
    return parser


def resolve_imgbb_key(args: argparse.Namespace) -> str:
    if args.imgbb_api_key:
        return args.imgbb_api_key.strip()

    import os

    value = os.environ.get("IMGBB_API_KEY")
    if value:
        return value.strip()

    key_path = Path(args.imgbb_api_key_file)
    if key_path.exists():
        value = key_path.read_text(encoding="utf-8").strip()
        if value:
            return value

    raise SystemExit(
        "Missing ImgBB API key. Set IMGBB_API_KEY, pass --imgbb-api-key, "
        "or put the key in imgbb_api_key.txt."
    )


def submit_nanobanana(
    api_key: str,
    prompt: str,
    image_urls: list[str],
    endpoint: str,
    aspect_ratio: str,
    resolution: str,
    output_format: str,
) -> str:
    if endpoint == "pro":
        submit = getattr(nb_script, "submit_generation_pro", None)
        if submit is None:
            raise RuntimeError("Pro endpoint is not implemented in batch_nanobananaapi.py yet.")
        return submit(
            api_key=api_key,
            prompt=prompt,
            image_urls=image_urls,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            output_format=output_format,
        )

    return nb_script.submit_generation(
        api_key=api_key,
        prompt=prompt,
        image_urls=image_urls,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        output_format=output_format,
    )


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.check_credits:
        api_key = nb_script.resolve_api_key(args)
        print(f"Remaining credits: {nb_script.check_credits(api_key)}")
        return

    input_dir = Path(args.input).resolve()
    raw_dir = Path(args.raw).resolve()
    final_dir = Path(args.final).resolve()
    logs_dir = Path(args.logs).resolve()
    url_map_path = Path(args.url_map).resolve()
    backup_dir = raw_dir / "_backup"
    ensure_workspace([input_dir, raw_dir, final_dir, logs_dir])

    log_path = logs_dir / "api_batch_pipeline.jsonl"
    sku_dirs = gen_script.list_sku_dirs(input_dir, args.sku or None)
    if args.limit:
        sku_dirs = sku_dirs[: args.limit]

    if not sku_dirs:
        print(f"No SKU folders found in {input_dir}")
        print("Expected format: 01_input_jeans/SKU/front.jpg + back.jpg + detail.jpg")
        return

    nb_api_key = None
    imgbb_api_key = None
    url_map = load_url_map(url_map_path)
    if not args.postprocess_only and not args.dry_run:
        nb_api_key = nb_script.resolve_api_key(args)
        imgbb_api_key = resolve_imgbb_key(args)

    print(f"Input: {input_dir}")
    print(f"ImgBB URL map: {url_map_path}")
    print(f"Raw first images: {raw_dir}")
    print(f"Final images: {final_dir}")
    print(f"NanoBanana endpoint: {args.endpoint}, resolution={args.resolution}")
    print(f"Styles: {len(sku_dirs)}")

    ok = 0
    failed = 0
    skipped = 0

    for index, sku_dir in enumerate(sku_dirs, start=1):
        sku = sku_dir.name
        raw_path = resolve_raw_path(raw_dir, sku, args.output_format)
        product_paths = gen_script.list_product_images(sku_dir, args.max_images)

        if not product_paths:
            print(f"[{index}/{len(sku_dirs)}] skip {sku}: no front/back/detail images")
            write_log(log_path, {"sku": sku, "status": "skipped", "reason": "no product images"})
            skipped += 1
            continue

        generated_now = False
        if args.dry_run:
            look = gen_script.LOOKS[(index - 1) % len(gen_script.LOOKS)]
            pose = gen_script.POSES[(index - 1) % len(gen_script.POSES)]
            top_style = gen_script.TOP_STYLES[(index - 1) % len(gen_script.TOP_STYLES)]
            prompt = gen_script.build_prompt(
                sku=sku,
                look=look,
                pose=pose,
                top_style=top_style,
                use_template=False,
            )
            cached = [
                path.name
                for path in product_paths
                if url_map.get(sku, {}).get(path.name)
            ]
            print(f"[{index}/{len(sku_dirs)}] dry-run {sku}: product_images={len(product_paths)}, cached_imgbb={len(cached)}, prompt_chars={len(prompt)}")
            ok += 1
            continue

        if not args.postprocess_only and (args.overwrite_api or not raw_path.exists()):
            if raw_path.exists() and args.overwrite_api:
                backup_path = backup_existing(raw_path, backup_dir)
                print(f"[{index}/{len(sku_dirs)}] backed up existing raw {sku}: {backup_path.name}")

            print(f"[{index}/{len(sku_dirs)}] generating raw {sku}: {', '.join(path.name for path in product_paths)}")
            assert nb_api_key is not None
            assert imgbb_api_key is not None
            try:
                image_urls = urls_for_product_images(
                    sku=sku,
                    product_paths=product_paths,
                    url_map=url_map,
                    imgbb_api_key=imgbb_api_key,
                    url_map_path=url_map_path,
                    reupload=args.reupload_images,
                    expiration=args.imgbb_expiration or None,
                    sleep=0.4,
                    retries=args.imgbb_retries,
                    timeout=args.imgbb_timeout,
                )
            except Exception as exc:
                failed += 1
                print(f"    ImgBB upload failed: {exc!r}")
                write_log(log_path, {"sku": sku, "status": "failed_imgbb", "error": repr(exc)})
                continue

            last_error = None
            for attempt in range(args.retries + 1):
                try:
                    look = gen_script.LOOKS[(index - 1) % len(gen_script.LOOKS)]
                    pose = gen_script.POSES[(index - 1) % len(gen_script.POSES)]
                    top_style = gen_script.TOP_STYLES[(index - 1) % len(gen_script.TOP_STYLES)]
                    prompt = gen_script.build_prompt(
                        sku=sku,
                        look=look,
                        pose=pose,
                        top_style=top_style,
                        use_template=False,
                    )
                    task_id = submit_nanobanana(
                        api_key=nb_api_key,
                        prompt=prompt,
                        image_urls=image_urls,
                        endpoint=args.endpoint,
                        aspect_ratio=args.aspect_ratio,
                        resolution=args.resolution,
                        output_format=args.output_format,
                    )
                    print(f"    task {task_id}")
                    result_url = nb_script.wait_for_result(
                        api_key=nb_api_key,
                        task_id=task_id,
                        poll_interval=args.poll_interval,
                        timeout_seconds=args.timeout,
                    )
                    response = requests.get(result_url, timeout=120)
                    response.raise_for_status()
                    raw_path.write_bytes(response.content)
                    with Image.open(raw_path) as downloaded:
                        downloaded.verify()
                    generated_now = True
                    print(f"    saved raw {raw_path}")
                    break
                except Exception as exc:
                    last_error = repr(exc)
                    print(f"    attempt {attempt + 1} failed: {last_error}")
                    if "insufficient" in last_error.lower() and "credit" in last_error.lower():
                        print("    insufficient credits; stopping retries")
                        break
                    if attempt < args.retries:
                        time.sleep(2 + attempt * 3)

            if last_error and not raw_path.exists():
                failed += 1
                write_log(log_path, {"sku": sku, "status": "failed_api", "error": last_error})
                continue
        elif raw_path.exists():
            print(f"[{index}/{len(sku_dirs)}] using preserved raw {sku}: {raw_path.name}")
        else:
            print(f"[{index}/{len(sku_dirs)}] skip {sku}: no raw image for postprocess-only")
            write_log(log_path, {"sku": sku, "status": "skipped", "reason": "missing raw image"})
            skipped += 1
            continue

        try:
            final_path, report = postprocess_one(
                sku_dir=sku_dir,
                raw_path=raw_path,
                final_dir=final_dir,
                sku=sku,
                color_strength=args.color_strength,
                seat_strength=args.seat_strength,
            )
            print(f"    saved final {final_path}")
            write_log(log_path, {
                "sku": sku,
                "status": "ok",
                "generated_now": generated_now,
                "raw": str(raw_path),
                "final": str(final_path),
                **report,
            })
            ok += 1
        except Exception as exc:
            failed += 1
            print(f"    postprocess failed: {exc!r}")
            write_log(log_path, {"sku": sku, "status": "failed_postprocess", "error": repr(exc)})

        if generated_now and args.sleep:
            time.sleep(args.sleep)

    print(f"Done. ok={ok}, skipped={skipped}, failed={failed}")
    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
