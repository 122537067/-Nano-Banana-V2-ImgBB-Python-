# Viney Jeans Batch Generator

Windows 本地网页工具：批量上传牛仔裤商品图，调用 NanoBananaAPI.ai 生成双视角模特图，再用 Python Pillow 完成本地校色、款号水印和局部形变后处理。

## 功能

- SKU 文件夹批量扫描
- ImgBB 商品图上传与 URL 缓存
- NanoBananaAPI.ai V2 生成
- 保留第一次 API 原图，防止后处理结果不理想
- 牛仔布颜色掩膜校色
- 款号水印
- 窄脚裤贴身、少皱褶提示词规则
- Windows 本地网页控制台
- dry-run、只后处理、指定款号重跑和积分检查

## 环境

- Windows 10/11
- Python 3.11 或更高版本
- NanoBananaAPI.ai API key
- ImgBB API key

## 安装

```powershell
git clone https://github.com/YOUR_NAME/YOUR_REPO.git
cd YOUR_REPO
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 首次设置与本地密钥

Windows 网页控制台第一次启动时会打开设置窗口。用户自行填写 NanoBananaAPI.ai key、ImgBB key 和工作目录。

设置保存在当前 Windows 用户目录：

```text
%LOCALAPPDATA%\VineyBatch
```

API key 不会回显到网页，也不会写进项目源码或 Git 仓库。配置目前是本机文件存储，请保护好自己的 Windows 用户账户。

命令行用户也可以复制示例文件，并在本机填写自己的 key：

```powershell
Copy-Item .\nanobanana_api_key.example.txt .\nanobanana_api_key.txt
Copy-Item .\imgbb_api_key.example.txt .\imgbb_api_key.txt
```

可选的 Gemini 手动测试：

```powershell
Copy-Item .\gemini_api_key.example.txt .\gemini_api_key.txt
```

真实 key 文件已被 `.gitignore` 排除。不要使用 `git add -f` 强制添加这些文件。

## 输入目录

```text
api_batch_workspace/01_input_jeans/
  ML2992/
    front.jpg
    back.jpg
    detail.jpg
```

支持 `.jpg`、`.jpeg`、`.png`、`.webp`。

## 启动 Windows 控制台

双击：

```text
VineyBatch_Windows.bat
```

或运行：

```powershell
.\.venv\Scripts\python.exe .\viney_windows_app.py
```

浏览器会打开本地地址 `http://127.0.0.1:8765`。服务只监听本机回环地址，不对局域网或公网开放。

## 命令行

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

## 输出目录

```text
api_batch_workspace/02_raw_api_first    第一次 API 原图
api_batch_workspace/03_final_color_sku  最终成品
api_batch_workspace/04_logs             日志和 ImgBB URL 缓存
```

这些目录中的用户图片、日志和缓存不会提交到 Git。

## 发布前安全检查

```powershell
git status --short --ignored
git grep -n -I -E "(api[_-]?key|authorization|bearer)"
git diff --cached
```

确认暂存区里没有真实 key、商品图、生成图、客户款号资料或私人路径后再提交。

## 隐私说明

- AI 生成由第三方云端 API 完成，不是纯本地生成。
- 商品参考图会上传到 ImgBB，并将公开图片 URL 提交给生成服务。
- 使用前请自行确认图片版权、客户授权、API 服务条款和隐私要求。
- 不要把自己的 key 文件、AppData 配置或运行日志发布到仓库。

## License

发布前请根据你的开放范围选择许可证。宽松开源常用 MIT；要求衍生版本同样开源可考虑 GPL-3.0。
