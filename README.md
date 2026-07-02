# Viney Jeans Batch Generator

Windows 本地网页工具：通过 NanoBananaAPI.ai + ImgBB 批量生成牛仔裤双视角模特图，并用 Python Pillow 完成本地校色、款号水印和局部形变后处理。

## 最简单使用方法

### 1. 下载并安装

需要 Windows 10/11 和 Python 3.11 或更高版本。

```powershell
git clone https://github.com/YOUR_NAME/YOUR_REPO.git
cd YOUR_REPO
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

也可以在 GitHub 点击 `Code -> Download ZIP`，解压后在程序目录执行后三条命令。

### 2. 一键启动

双击：

```text
VineyBatch_Windows.bat
```

程序会自动打开本地网页：

```text
http://127.0.0.1:8765
```

### 3. 第一次设置

首次打开时，在设置窗口填写：

- NanoBananaAPI.ai API key
- ImgBB API key
- 输入、raw、final 和日志目录

配置只保存在当前 Windows 用户的：

```text
%LOCALAPPDATA%\VineyBatch
```

保存后的 key 不会在网页中回显，也不会写入 Git 仓库。

### 4. 放入商品图

点击页面上的 `打开输入`，每条裤子建立一个款号文件夹：

```text
01_input_jeans/
  ML2992/
    front.jpg
    back.jpg
    detail.jpg
```

支持 `.jpg`、`.jpeg`、`.png`、`.webp`。

### 5. 开始生成

1. 点击 `刷新`，确认款号和三张源图完整。
2. 建议先点 `预览检查`，该操作不会上传、不会扣积分。
3. 点击 `生成新增款号`。
4. 在页面右侧查看 raw 首图和 final 成品。

已有 raw 首图的款号默认不会重复调用 API。需要重新生成时，勾选款号并点击 `重跑选中`。

## 界面预览

![Viney Windows 批量生成器界面](docs/images/windows-console.png)

## 软件介绍

本项目用于批量处理牛仔裤商品图：将本地 `front/back/detail` 上传到 ImgBB，调用 NanoBananaAPI.ai 生成同一女性模特的正反双视角商品图，再在本地完成颜色修正、局部形变和款号水印。

AI 生图在云端完成，本地 Pillow 后处理主要使用 CPU，不要求独立显卡。

## 主要功能

- SKU 文件夹批量扫描
- ImgBB 商品图上传和 URL 缓存
- NanoBananaAPI.ai V2 生成
- 保留第一次 API 原图，避免后处理结果不可恢复
- 牛仔布颜色掩膜校色
- 款号水印
- 臀部区域轻微局部形变
- 窄脚裤贴身、少皱褶提示词规则
- Windows 本地网页控制台
- dry-run、只后处理、指定款号重跑和积分检查

## 输出目录

```text
api_batch_workspace/02_raw_api_first    第一次 API 原图
api_batch_workspace/03_final_color_sku  最终成品
api_batch_workspace/04_logs             日志和 ImgBB URL 缓存
```

用户商品图、生成图、日志和 URL 缓存已被 `.gitignore` 排除。

## 常用命令

```powershell
# 不上传、不扣积分
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --dry-run

# 生成新增款号，已有 raw 默认跳过
.\.venv\Scripts\python.exe .\api_batch_pipeline.py

# 不调用生成 API，只重新后处理
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --postprocess-only

# 重跑指定款号，旧 raw 自动备份
.\.venv\Scripts\python.exe .\api_batch_pipeline.py --sku VL510 --overwrite-api
```

## 命令行密钥配置

网页控制台用户直接使用首次设置即可。命令行用户可以复制示例文件：

```powershell
Copy-Item .\nanobanana_api_key.example.txt .\nanobanana_api_key.txt
Copy-Item .\imgbb_api_key.example.txt .\imgbb_api_key.txt
```

可选的 Gemini 手动测试：

```powershell
Copy-Item .\gemini_api_key.example.txt .\gemini_api_key.txt
```

真实 key 文件已被 `.gitignore` 排除。不要使用 `git add -f` 强制添加。

## 开源安全检查

提交前执行：

```powershell
git status --short --ignored
git diff --cached
```

仓库包含 Gitleaks GitHub Actions，每次 push 和 pull request 会自动检查秘密信息。

请勿把以下内容提交或打包分享：

- 真实 API key
- `%LOCALAPPDATA%\VineyBatch` 用户配置
- 商品源图和客户资料
- raw、final、日志和 ImgBB URL 缓存

## 隐私说明

- AI 生成由第三方云端 API 完成，不是纯本地生成。
- 商品参考图会上传至 ImgBB，并将公开图片 URL 提交给生成服务。
- 使用前请自行确认图片版权、客户授权、API 服务条款和隐私要求。
- 本地网页服务只监听 `127.0.0.1`，不会主动开放到局域网或公网。

## License

正式发布前请选择许可证。允许商业使用可选择 MIT；要求衍生项目继续开源可考虑 GPL-3.0。
