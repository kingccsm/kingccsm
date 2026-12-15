# ImageSlim

一个带图形界面的批量图片压缩与格式转换工具。基于 **Python + Tkinter + Pillow**，可以一次性把整个文件夹的图片压缩、等比缩放、转换格式，并实时显示节省了多少磁盘空间。

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## 功能特性

- **批量处理**：一次添加多张图片，或直接导入整个文件夹（含子目录）
- **格式转换**：在保持原格式 / JPEG / PNG / WEBP 之间自由转换
- **质量调节**：滑块控制压缩质量（1–100），实时预览数值
- **等比缩放**：可选限制最长边，只缩小不放大，保持宽高比
- **透明处理**：转 JPEG 时自动把透明背景填充为白色，避免黑边
- **元数据控制**：按需保留 EXIF 信息（默认去除以减小体积）
- **命名后缀**：自定义输出文件名后缀，自动避免覆盖已有文件
- **实时反馈**：进度条 + 逐张日志，处理完成后统计节省空间
- **后台线程**：处理过程不卡界面

## 安装

需要 Python 3.8 或更高版本。

```bash
# 克隆仓库
git clone https://github.com/kingccsm/kingccsm.git
cd kingccsm

# 安装依赖（仅 Pillow 一个）
python -m pip install -r requirements.txt
```

> 如果你的 Python 缺少 tkinter（部分精简发行版），Linux 下可用 `sudo apt install python3-tk` 安装。

## 使用方法

```bash
python image_compress.py
```

启动后：

1. 点击 **添加图片** 或 **添加文件夹** 导入要处理的图片
2. 在 **处理设置** 中选择输出格式、调节质量、设置缩放与输出目录
3. 点击 **开始处理**，等待进度完成
4. 到输出目录查看结果

### 参数说明

| 选项 | 说明 |
| --- | --- |
| 输出格式 | 保持原格式，或统一转为 JPEG / PNG / WEBP |
| 压缩质量 | 数值越低体积越小、画质越差；JPEG/WEBP 一般 75–85 够用 |
| 限制最长边 | 勾选后按像素等比缩放，只缩小不放大 |
| 保留 EXIF | 拍摄参数等信息；去除可进一步减小体积 |
| 文件名后缀 | 输出文件名 = 原名 + 后缀 + 扩展名 |
| 输出目录 | 留空时默认在首张图片所在目录创建 `slim_output` |

## 支持的格式

输入：JPG、JPEG、PNG、WEBP、BMP、TIFF
输出：原格式 / JPEG / PNG / WEBP

## 项目结构

```
.
├── image_compress.py   # 主程序（GUI + 处理逻辑）
├── requirements.txt    # 依赖声明
├── CHANGELOG.md        # 更新记录
├── LICENSE             # MIT 许可证
└── README.md
```

## 常见问题

**Q：转 JPEG 后透明图片变成白底？**
A：这是设计如此。JPEG 不支持透明通道，程序会把透明区域填充为白色，避免默认的黑边。

**Q：为什么有些图片体积反而变大了？**
A：如果原图已经高度压缩，转成 PNG 或设置高质量时可能变大。建议保持原格式或使用 JPEG/WEBP 并调低质量。

## 许可证

[MIT](LICENSE) © kingccsm
