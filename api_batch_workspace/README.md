# API Batch Workspace

Put jeans product folders into `01_input_jeans`.

Expected format:

```text
01_input_jeans/
  ML2992/
    front.jpg or front.png
    back.jpg or back.png
    detail.jpg or detail.png
  MR3001/
    front.jpg
    back.png
    detail.jpg
```

Supported image formats: `.jpg`, `.jpeg`, `.png`, `.webp`.

Run from the repository root:

Create two local key files first:

```text
nanobanana_api_key.txt
imgbb_api_key.txt
```

The pipeline uploads `front/back/detail` images to ImgBB, sends those public URLs to NanoBananaAPI.ai, saves the untouched first API result, then creates the final corrected image.

```powershell
.\.venv\Scripts\python.exe .\api_batch_pipeline.py
```

Outputs:

- `02_raw_api_first`: first untouched NanoBananaAPI.ai image for each style. These are preserved and skipped on later runs.
- `03_final_color_sku`: color-corrected images with style-number watermark.
- `04_logs`: generation/postprocess logs and the cached ImgBB URL map.

Useful commands:

```powershell
# Only run a few styles for testing
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --limit 2

# Validate folders and cached URLs without uploading or spending API credits
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --dry-run

# Check NanoBananaAPI.ai credits
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --check-credits

# Reprocess existing raw images without calling the API
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --postprocess-only

# Regenerate API raw images; existing raw images are backed up first
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --overwrite-api

# Force product-image re-upload to ImgBB
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --reupload-images
```

Default API choice: NanoBananaAPI.ai `generate-2` / V2 at `2K`, `3:4`, PNG. This is the fastest practical choice for batch work because it costs less than Pro and still accepts multiple product-reference URLs.
