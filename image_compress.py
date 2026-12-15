#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ImageSlim - 批量图片压缩与格式转换工具

一个带图形界面的桌面小工具：把一整文件夹的图片批量压缩、缩放、转换格式，
支持调节质量、按最长边缩放、保留/去除元数据，并实时显示节省的空间。

依赖：Python 3.8+ 与 Pillow。启动方式：python image_compress.py
"""

from __future__ import annotations

import os
import sys
import threading
import queue
from pathlib import Path
from typing import List, Optional, Tuple

try:
    from PIL import Image, ImageOps, UnidentifiedImageError
except ImportError:
    sys.exit(
        "缺少依赖 Pillow。请先安装：\n"
        "    python -m pip install -r requirements.txt\n"
        "然后再运行本程序。"
    )

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_TITLE = "ImageSlim - 批量图片压缩转换"
SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
FORMAT_OPTIONS = ("保持原格式", "JPEG", "PNG", "WEBP")
FORMAT_TO_PIL = {"JPEG": "JPEG", "PNG": "PNG", "WEBP": "WEBP"}
DEFAULT_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def human_size(num_bytes: int) -> str:
    """把字节数转成人类可读的大小。"""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} GB"


class ImageSlimApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("860x620")
        self.root.minsize(760, 540)

        self.files: List[Path] = []
        self.msg_queue: queue.Queue = queue.Queue()
        self.running = False

        # 选项变量
        self.fmt_var = tk.StringVar(value="JPEG")
        self.quality_var = tk.IntVar(value=82)
        self.resize_var = tk.BooleanVar(value=False)
        self.maxside_var = tk.StringVar(value="1920")
        self.exif_var = tk.BooleanVar(value=False)
        self.outdir_var = tk.StringVar()
        self.suffix_var = tk.StringVar(value="_slim")

        self._build_ui()
        self.root.after(120, self._drain_queue)
    # ---------- 界面搭建 ----------
    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        # 顶部：文件列表
        top = ttk.LabelFrame(main, text="图片列表", padding=8)
        top.pack(fill=tk.BOTH, expand=True, side=tk.TOP)

        btn_row = ttk.Frame(top)
        btn_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(btn_row, text="添加图片", command=self.add_files).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_row, text="添加文件夹", command=self.add_folder).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_row, text="移除选中", command=self.remove_selected).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_row, text="清空", command=self.clear_files).pack(side=tk.LEFT)

        list_frame = ttk.Frame(top)
        list_frame.pack(fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        self.listbox = tk.Listbox(
            list_frame, selectmode=tk.EXTENDED, yscrollcommand=scroll.set,
            activestyle="none", font=("Segoe UI", 9)
        )
        scroll.config(command=self.listbox.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.count_var = tk.StringVar(value="共 0 张图片")
        ttk.Label(top, textvariable=self.count_var, foreground="#666").pack(anchor="w", pady=(6, 0))

        # 中部：参数设置
        mid = ttk.LabelFrame(main, text="处理设置", padding=8)
        mid.pack(fill=tk.X, pady=8)

        ttk.Label(mid, text="输出格式：").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        fmt_combo = ttk.Combobox(mid, textvariable=self.fmt_var, values=FORMAT_OPTIONS,
                                 state="readonly", width=12)
        fmt_combo.grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(mid, text="压缩质量：").grid(row=0, column=2, sticky="w", padx=(16, 6), pady=4)
        self.quality_scale = ttk.Scale(mid, from_=1, to=100, orient=tk.HORIZONTAL,
                                       variable=self.quality_var, length=150,
                                       command=self._on_quality)
        self.quality_scale.grid(row=0, column=3, sticky="w", pady=4)
        self.quality_label = ttk.Label(mid, text="82")
        self.quality_label.grid(row=0, column=4, sticky="w", padx=(8, 0), pady=4)

        ttk.Checkbutton(mid, text="限制最长边", variable=self.resize_var).grid(
            row=1, column=0, sticky="w", pady=4)
        self.maxside_entry = ttk.Entry(mid, textvariable=self.maxside_var, width=8)
        self.maxside_entry.grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(mid, text="像素（等比缩放，仅缩不放）").grid(
            row=1, column=2, columnspan=2, sticky="w", padx=(6, 0), pady=4)

        ttk.Checkbutton(mid, text="保留 EXIF / 元数据", variable=self.exif_var).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=4)

        ttk.Label(mid, text="文件名后缀：").grid(row=2, column=2, sticky="w", padx=(16, 6), pady=4)
        ttk.Entry(mid, textvariable=self.suffix_var, width=12).grid(row=2, column=3, sticky="w", pady=4)

        ttk.Label(mid, text="输出目录：").grid(row=3, column=0, sticky="w", pady=4)
        self.outdir_entry = ttk.Entry(mid, textvariable=self.outdir_var, width=48)
        self.outdir_entry.grid(row=3, column=1, columnspan=3, sticky="we", pady=4)
        ttk.Button(mid, text="浏览…", command=self.choose_outdir).grid(row=3, column=4, padx=(6, 0), pady=4)
        mid.columnconfigure(1, weight=1)
        # 底部：执行 + 日志
        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.BOTH, expand=True)

        action = ttk.Frame(bottom)
        action.pack(fill=tk.X, pady=(0, 6))
        self.run_btn = ttk.Button(action, text="开始处理", command=self.start, width=14)
        self.run_btn.pack(side=tk.LEFT)
        self.progress = ttk.Progressbar(action, mode="determinate", length=360)
        self.progress.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(action, textvariable=self.status_var, width=14).pack(side=tk.LEFT)

        log_frame = ttk.LabelFrame(bottom, text="处理日志", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log = tk.Text(log_frame, height=8, state=tk.DISABLED, font=("Consolas", 9),
                           wrap=tk.NONE)
        log_scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log.yview)
        self.log.config(yscrollcommand=log_scroll.set)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _on_quality(self, _value: str = "") -> None:
        self.quality_label.config(text=str(int(self.quality_var.get())))

    # ---------- 文件操作 ----------
    def add_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择图片", filetypes=[("图片文件", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"),
                                        ("所有文件", "*.*")]
        )
        added = 0
        for p in paths:
            if self._add_one(Path(p)):
                added += 1
        self._refresh_list()
        if added:
            self._log(f"添加 {added} 张图片")

    def add_folder(self) -> None:
        folder = filedialog.askdirectory(title="选择文件夹（含子目录）")
        if not folder:
            return
        added = 0
        for root, _dirs, files in os.walk(folder):
            for name in files:
                if self._add_one(Path(root) / name):
                    added += 1
        self._refresh_list()
        self._log(f"从文件夹添加 {added} 张图片")

    def _add_one(self, path: Path) -> bool:
        if path.suffix.lower() not in SUPPORTED_EXTS:
            return False
        if path in self.files:
            return False
        self.files.append(path)
        return True

    def remove_selected(self) -> None:
        idxs = list(self.listbox.curselection())
        for i in reversed(idxs):
            if 0 <= i < len(self.files):
                del self.files[i]
        self._refresh_list()

    def clear_files(self) -> None:
        self.files.clear()
        self._refresh_list()

    def choose_outdir(self) -> None:
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.outdir_var.set(d)

    def _refresh_list(self) -> None:
        self.listbox.delete(0, tk.END)
        for f in self.files:
            self.listbox.insert(tk.END, str(f))
        self.count_var.set(f"共 {len(self.files)} 张图片")
    # ---------- 处理逻辑 ----------
    def start(self) -> None:
        if self.running:
            return
        if not self.files:
            messagebox.showinfo(APP_TITLE, "请先添加要处理的图片。")
            return
        maxside_raw = self.maxside_var.get().strip()
        if self.resize_var.get():
            try:
                maxside = int(maxside_raw)
                if maxside < 16:
                    raise ValueError
            except ValueError:
                messagebox.showerror(APP_TITLE, "最长边必须是大于等于 16 的整数。")
                return
        else:
            maxside = 0

        outdir = self.outdir_var.get().strip()
        if not outdir:
            first_parent = self.files[0].parent
            outdir = str(first_parent / "slim_output")
            self.outdir_var.set(outdir)

        self.running = True
        self.run_btn.config(state=tk.DISABLED)
        self.progress["value"] = 0
        self.progress["maximum"] = len(self.files)
        self.status_var.set("处理中…")
        self._log(f"开始处理 {len(self.files)} 张图片 -> {outdir}")

        t = threading.Thread(
            target=self._worker,
            args=(list(self.files), outdir, self.fmt_var.get(),
                  int(self.quality_var.get()), self.resize_var.get(), maxside,
                  self.exif_var.get(), self.suffix_var.get().strip()),
            daemon=True,
        )
        t.start()

    def _worker(self, files: List[Path], outdir: str, fmt: str, quality: int,
                do_resize: bool, maxside: int, keep_exif: bool, suffix: str) -> None:
        out_path = Path(outdir)
        try:
            out_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.msg_queue.put(("error", f"无法创建输出目录：{e}"))
            self.msg_queue.put(("done", 0, 0, 0))
            return

        ok = fail = 0
        saved_before = saved_after = 0
        total = len(files)

        for i, src in enumerate(files, 1):
            try:
                before = src.stat().st_size
                dst = self._process_one(src, out_path, fmt, quality, do_resize,
                                        maxside, keep_exif, suffix)
                after = dst.stat().st_size
                saved_before += before
                saved_after += after
                ok += 1
                self.msg_queue.put(("log", f"[{i}/{total}] {src.name} "
                                            f"{human_size(before)} -> {human_size(after)}"))
            except Exception as e:  # noqa: BLE001 - 单张失败不应中断批次
                fail += 1
                self.msg_queue.put(("log", f"[{i}/{total}] 失败：{src.name} - {e}"))
            self.msg_queue.put(("progress", i))

        self.msg_queue.put(("done", ok, fail, saved_before - saved_after))
    def _process_one(self, src: Path, out_path: Path, fmt: str, quality: int,
                     do_resize: bool, maxside: int, keep_exif: bool, suffix: str) -> Path:
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            exif = img.info.get("exif") if keep_exif else None

            if do_resize and maxside > 0:
                w, h = img.size
                longest = max(w, h)
                if longest > maxside:
                    ratio = maxside / longest
                    new_size = (max(1, int(w * ratio)), max(1, int(h * ratio)))
                    img = img.resize(new_size, Image.LANCZOS)

            target = FORMAT_TO_PIL.get(fmt)
            if target is None:
                target = (img.format or "JPEG").upper()
                if target == "JPG":
                    target = "JPEG"

            # JPEG 不支持透明通道，需转成 RGB
            save_img = img
            if target == "JPEG" and img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    rgba = img.convert("RGBA")
                    bg.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    bg.paste(img, mask=img.getchannel("A"))
                save_img = bg

            ext = DEFAULT_EXT.get(target, src.suffix.lower())
            name = f"{src.stem}{suffix}{ext}"
            dst = out_path / name
            counter = 1
            while dst.exists():
                dst = out_path / f"{src.stem}{suffix}_{counter}{ext}"
                counter += 1

            save_kwargs = {}
            if target in ("JPEG", "WEBP"):
                save_kwargs["quality"] = quality
                if target == "WEBP":
                    save_kwargs["method"] = 6
            if target == "PNG":
                save_kwargs["compress_level"] = max(1, min(9, quality // 12))
            if exif and target in ("JPEG", "WEBP", "PNG", "TIFF"):
                save_kwargs["exif"] = exif

            save_img.save(dst, format=target, **save_kwargs)
            return dst

    # ---------- 线程安全 UI 更新 ----------
    def _drain_queue(self) -> None:
        try:
            while True:
                item = self.msg_queue.get_nowait()
                kind = item[0]
                if kind == "log":
                    self._log(item[1])
                elif kind == "progress":
                    self.progress["value"] = item[1]
                elif kind == "error":
                    messagebox.showerror(APP_TITLE, item[1])
                elif kind == "done":
                    self._finish(*item[1:])
        except queue.Empty:
            pass
        self.root.after(120, self._drain_queue)

    def _finish(self, ok: int, fail: int, saved: int) -> None:
        self.running = False
        self.run_btn.config(state=tk.NORMAL)
        self.status_var.set("完成")
        sign = "节省" if saved >= 0 else "增加"
        self._log(f"处理完成：成功 {ok} 张，失败 {fail} 张，{sign} {human_size(abs(saved))}。")
        messagebox.showinfo(APP_TITLE, f"处理完成！\n成功 {ok} 张，失败 {fail} 张\n"
                                        f"{sign}空间：{human_size(abs(saved))}")

    def _log(self, text: str) -> None:
        self.log.config(state=tk.NORMAL)
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.config(state=tk.DISABLED)


def main() -> None:
    root = tk.Tk()
    ImageSlimApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
