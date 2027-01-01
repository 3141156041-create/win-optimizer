# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""Tk fallback window (--tk): health scan summary."""
import tkinter as tk

from . import engine


def main(argv=None):
    root = tk.Tk()
    root.title("Windows深度优化")
    root.geometry("620x420")
    tk.Label(root, text="Windows深度优化",
             font=("", 16, "bold")).pack(pady=14)
    out = tk.Text(root, height=14, wrap="word")
    out.pack(fill="both", expand=True, padx=20, pady=8)

    def run():
        h = engine.health_scan()
        out.delete("1.0", "end")
        out.insert("end", "健康分 %d\n疑似流氓/捆绑 %d\n可清理 %.1f MB\n"
                   "建议禁用启动项 %d\n%s\n"
                   % (h["score"], h["risky_apps"], h["cleanup_mb"],
                      h["startup_suggest"],
                      "示例数据（非 Windows）" if h["demo"] else ""))

    tk.Button(root, text="一键扫描", command=run).pack(pady=6)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
