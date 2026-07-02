# Viney Windows Batch App

Double-click this file:

```text
VineyBatch_Windows.bat
```

It starts the local browser UI:

```text
http://127.0.0.1:8765
```

On first launch, enter the NanoBananaAPI.ai key, ImgBB key, and local folders in the setup dialog. User configuration is stored under:

```text
%LOCALAPPDATA%\VineyBatch
```

The UI never returns saved key values to the browser.

Default folders:

```text
api_batch_workspace/01_input_jeans      input SKU folders
api_batch_workspace/02_raw_api_first    preserved first API images
api_batch_workspace/03_final_color_sku  final processed images
api_batch_workspace/04_logs             logs and ImgBB URL cache
```

Each SKU folder should look like this:

```text
SKU/
  front.jpg or front.png
  back.jpg or back.png
  detail.jpg or detail.png
```

Buttons:

- Check credits: checks NanoBananaAPI.ai credits only.
- Dry run: validates files, prompts, and URL cache without uploading or spending credits.
- Generate new: safe default; SKUs with an existing raw image skip the API call.
- Postprocess only: no API call; color correction and SKU watermark only.
- Rerun selected: regenerates selected SKUs only; existing raw files are backed up first.

Key files:

```text
nanobanana_api_key.txt
imgbb_api_key.txt
```

Do not share your own key files. Each user should create their own key files locally.
