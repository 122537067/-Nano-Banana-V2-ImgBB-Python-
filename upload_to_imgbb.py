from __future__ import annotations

import argparse
import json
import mimetypes
import os
import time
from pathlib import Path
from typing import Any

import requests


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_NAMES = ("front", "back", "detail", "texture", "zheng", "qian", "hou", "xijie")


def image_sort_key(path: Path) -> tuple[int, str]:
    name = path.stem.lower()
    if any(word in name for word in ("front", "zheng", "qian")):
        return (0, name)
    if any(word in name for word in ("back", "hou")):
        return (1, name)
    if any(word in name for word in ("texture", "detail", "xijie")):
        return (2, name)
    return (3, name)


def list_sku_dirs(root: Path) -> list[Path]:
    ignored = {".venv", "__pycache__", "gemini_output", "nanobanana_output"}
    return sorted(
        [path for path in root.iterdir() if path.is_dir() and path.name not in ignored and not path.name.startswith(".")],
        key=lambda path: path.name,
    )


def list_product_images(sku_dir: Path) -> list[Path]:
    images = [
        path
        for path in sku_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTS
        and any(name in path.stem.lower() for name in ALLOWED_NAMES)
    ]
    return sorted(images, key=image_sort_key)


def sanitize_error(text: str, api_key: str) -> str:
    return text.replace(api_key, "[IMGBB_API_KEY]")


def upload_image(api_key: str, path: Path, expiration: int | None, timeout: int = 240) -> str:
    params: dict[str, Any] = {"key": api_key, "name": f"{path.parent.name}_{path.stem}"}
    if expiration:
        params["expiration"] = expiration

    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with path.open("rb") as handle:
        response = requests.post(
            "https://api.imgbb.com/1/upload",
            files={"image": (path.name, handle, mime_type)},
            params=params,
            timeout=timeout,
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"ImgBB returned non-JSON response for {path}: HTTP {response.status_code}") from exc

    if not payload.get("success"):
        raise RuntimeError(f"ImgBB upload failed for {path}: {json.dumps(payload, ensure_ascii=False)[:1000]}")

    data = payload.get("data") or {}
    url = (data.get("url") or data.get("display_url") or "").strip()
    if not url:
        raise RuntimeError(f"No direct URL returned for {path}: {json.dumps(payload, ensure_ascii=False)[:1000]}")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload local jeans product images to ImgBB.")
    parser.add_argument("--root", default=".", help="Root folder whose subfolders are style numbers.")
    parser.add_argument("--out", default="nanobanana_image_urls.json", help="Output URL map JSON.")
    parser.add_argument("--api-key-file", default="imgbb_api_key.txt", help="File containing ImgBB API key.")
    parser.add_argument("--expiration", type=int, default=0, help="Optional expiration in seconds; 0 means no expiration.")
    parser.add_argument("--overwrite", action="store_true", help="Re-upload files already present in the URL map.")
    parser.add_argument("--timeout", type=int, default=240, help="Upload request timeout in seconds.")
    parser.add_argument("--sleep", type=float, default=0.4, help="Pause between uploads.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    out_path = Path(args.out).resolve()
    key_path = Path(args.api_key_file)
    if not key_path.exists():
        raise SystemExit(f"Missing ImgBB API key file: {key_path}")
    api_key = key_path.read_text(encoding="utf-8").strip()
    if not api_key:
        raise SystemExit(f"ImgBB API key file is empty: {key_path}")

    existing: dict[str, dict[str, str]] = {}
    if out_path.exists():
        existing = json.loads(out_path.read_text(encoding="utf-8"))

    result: dict[str, dict[str, str]] = existing
    sku_dirs = list_sku_dirs(root)
    total = sum(len(list_product_images(sku_dir)) for sku_dir in sku_dirs)
    print(f"Found {len(sku_dirs)} style folders, {total} product images")

    uploaded = skipped = failed = 0
    for sku_dir in sku_dirs:
        sku = sku_dir.name
        result.setdefault(sku, {})
        for image_path in list_product_images(sku_dir):
            if image_path.name in result[sku] and not args.overwrite:
                print(f"skip {sku}/{image_path.name}")
                skipped += 1
                continue
            try:
                print(f"upload {sku}/{image_path.name}")
                url = upload_image(api_key, image_path, args.expiration or None, timeout=args.timeout)
                result[sku][image_path.name] = url
                out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                uploaded += 1
                if args.sleep:
                    time.sleep(args.sleep)
            except Exception as exc:
                failed += 1
                print(f"failed {sku}/{image_path.name}: {sanitize_error(str(exc), api_key)}")

    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Done. uploaded={uploaded}, skipped={skipped}, failed={failed}")
    print(f"URL map: {out_path}")
    if failed:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
