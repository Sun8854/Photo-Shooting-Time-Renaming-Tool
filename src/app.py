"""Tkinter UI for the EXIF photo renamer."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import List

from renamer import RenamePlan, apply_renames, plan_directory, plan_files


class PhotoRenamerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("照片拍摄时间重命名")
        self.root.geometry("960x600")
        self.root.minsize(720, 420)

        self.directory: Path | None = None
        self.target_files: List[Path] | None = None
        self.plans: List[RenamePlan] = []

        self._build_style()
        self._build_ui()

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(
            "Accent.TButton",
            background="#1f6feb",
            foreground="#ffffff",
            padding=8,
            font=("Segoe UI Semibold", 11),
        )
        style.map("Accent.TButton", background=[("active", "#245cd8")])

        style.configure(
            "TLabel",
            background="#0d1117",
            foreground="#e6edf3",
            font=("Segoe UI", 11),
        )
        style.configure(
            "Status.TLabel",
            background="#111827",
            foreground="#9ca3af",
            font=("Consolas", 10),
        )
        style.configure(
            "Card.TFrame",
            background="#111827",
            relief="ridge",
            borderwidth=1,
        )
        style.configure(
            "TFrame",
            background="#0d1117",
        )
        style.configure(
            "Treeview",
            background="#0d1117",
            fieldbackground="#0d1117",
            foreground="#e6edf3",
            font=("Consolas", 10),
            rowheight=28,
        )
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))

    def _build_ui(self) -> None:
        self.root.configure(bg="#0d1117")

        header = ttk.Frame(self.root, padding=(20, 16), style="TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="照片重命名工具", font=("Segoe UI Semibold", 18)).pack(anchor="w")
        ttk.Label(
            header,
            text="将照片按拍摄时间重新命名，避免手动整理的痛点。",
            foreground="#9ca3af",
        ).pack(anchor="w", pady=(4, 0))

        card = ttk.Frame(self.root, padding=16, style="Card.TFrame")
        card.pack(fill="x", padx=20, pady=(0, 12))

        path_row = ttk.Frame(card, style="TFrame")
        path_row.pack(fill="x", pady=(0, 8))
        ttk.Label(path_row, text="选择来源：", width=12).pack(side="left")

        self.path_var = tk.StringVar()
        path_entry = ttk.Entry(path_row, textvariable=self.path_var, state="readonly")
        path_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(path_row, text="浏览文件夹...", command=self.choose_directory).pack(side="left")
        ttk.Button(path_row, text="选择文件...", command=self.choose_files).pack(side="left", padx=(4, 0))

        action_row = ttk.Frame(card, style="TFrame")
        action_row.pack(fill="x")
        ttk.Button(
            action_row,
            text="预览",
            command=self.load_preview,
        ).pack(side="left")
        ttk.Button(
            action_row,
            text="开始重命名",
            style="Accent.TButton",
            command=self.start_rename,
        ).pack(side="left", padx=(8, 0))

        table_frame = ttk.Frame(self.root, padding=(20, 0), style="TFrame")
        table_frame.pack(fill="both", expand=True)

        columns = ("original", "target", "taken_at", "reason")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("original", text="原文件名")
        self.tree.heading("target", text="新文件名")
        self.tree.heading("taken_at", text="拍摄时间")
        self.tree.heading("reason", text="状态")

        self.tree.column("original", width=220, anchor="w")
        self.tree.column("target", width=220, anchor="w")
        self.tree.column("taken_at", width=160, anchor="center")
        self.tree.column("reason", width=240, anchor="w")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        status_bar = ttk.Frame(self.root, padding=(20, 10), style="TFrame")
        status_bar.pack(fill="x")
        self.status_var = tk.StringVar(value="请选择文件或文件夹并点击预览")
        ttk.Label(status_bar, textvariable=self.status_var, style="Status.TLabel").pack(anchor="w")
    def choose_directory(self) -> None:
        chosen = filedialog.askdirectory(mustexist=True)
        if not chosen:
            return
        self.directory = Path(chosen)
        self.target_files = None
        self.path_var.set(chosen)
        self.status_var.set("已选择文件夹，请点击预览以载入文件")
        self.plans = []
        self.tree.delete(*self.tree.get_children())

    def choose_files(self) -> None:
        chosen = filedialog.askopenfilenames()
        if not chosen:
            return
        self.target_files = [Path(p) for p in chosen]
        self.directory = None
        self.path_var.set(f"已选择 {len(self.target_files)} 个文件")
        self.status_var.set("已选择文件，请点击预览以载入")
        self.plans = []
        self.tree.delete(*self.tree.get_children())

    def load_preview(self) -> None:
        if not self.directory and not self.target_files:
            messagebox.showinfo("提醒", "请先选择文件夹或文件")
            return

        self.status_var.set("读取中...")
        self.root.update_idletasks()

        if self.directory:
            self.plans = plan_directory(self.directory)
        else:
            self.plans = plan_files(self.target_files)

        self._refresh_table(self.plans)

        ready = sum(1 for p in self.plans if p.will_rename)
        self.status_var.set(f"预览完成：{ready} 个文件可重新命名")
        self.status_var.set(f"预览完成：{ready} 个文件可重新命名")

    def start_rename(self) -> None:
        if not self.plans:
            messagebox.showinfo("提醒", "请先点击预览生成清单")
            return

        ready = [p for p in self.plans if p.will_rename]
        if not ready:
            messagebox.showinfo("提醒", "目前没有可重新命名的文件")
            return

        confirmed = messagebox.askyesno(
            "确认", f"将重新命名 {len(ready)} 个文件，是否继续？"
        )
        if not confirmed:
            return

        results = apply_renames(self.plans)
        self.plans = results
        self._refresh_table(results)

        success = sum(1 for p in results if "完成" in p.reason)
        failed = sum(1 for p in results if p.reason.startswith("失败"))
        skipped = len(results) - success - failed
        self.status_var.set(
            f"完成：成功 {success}、失败 {failed}、跳过 {skipped}"
        )
        messagebox.showinfo(
            "完成",
            f"重新命名完成！成功 {success}，失败 {failed}，跳过 {skipped}。",
        )

    def _refresh_table(self, plans: List[RenamePlan]) -> None:
        self.tree.delete(*self.tree.get_children())
        for plan in plans:
            taken = plan.taken_at.strftime("%Y-%m-%d %H:%M:%S") if plan.taken_at else "-"
            target_name = plan.target.name if plan.will_rename else (
                plan.target.name if plan.target != plan.source else "-"
            )
            self.tree.insert(
                "",
                "end",
                values=(plan.source.name, target_name, taken, plan.reason),
            )


def main() -> None:
    root = tk.Tk()
    PhotoRenamerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
