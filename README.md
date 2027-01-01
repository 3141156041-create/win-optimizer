# Windows深度优化 · Win Optimizer

流氓/捆绑软件扫描卸载、顽固文件强制删除、垃圾清理与可逆优化，双击打开窗口，10 大语言。

## 功能
- **流氓软件扫描**：读取注册表卸载项，按捆绑/广告弹窗/主页锁定/无发布者/装在临时目录等特征评分分级，一键启动官方卸载程序。
- **强制删除**：查占用进程（Restart Manager）、解除只读、长路径删除、改名后删、取回权限（管理员 takeown/icacls）、删不掉登记重启删除（MoveFileEx）。系统关键目录与关键进程永不删除/结束。
- **清理优化**：临时文件、更新缓存、缩略图缓存、崩溃转储、回收站等扫描后勾选清理，占用中的跳过；启动项禁用、DNS 刷新、高性能电源、服务/视觉/长路径优化，改动自动备份可恢复。
- **安全**：删除/卸载/改设置都要确认，强制删除需输入确认词；操作前提示创建系统还原点；只用系统公开接口，不装驱动、不绕 UAC/Defender。非 Windows 显示明确标注的示例数据。

## 用法
双击 exe 打开窗口；命令行：`win-optimizer scan|apps|clean|plan <路径>|delete <路径> --confirm-word DELETE|update`，`--lang` 切换语言。

## 📥 下载直接使用 / Download & run

- **免安装版**：到本仓库 **Releases** 页面下载对应系统的安装包（Windows 为 `.exe`），双击即打开窗口，无需命令行、无需装 Python。
- **源码一键启动**（需 Python 3.10+）：Windows 双击 `start-windows.bat`，Linux 运行 `./start-linux.sh`，或双击桌面启动脚本。
- 打包与发布说明见 [PACKAGING.md](PACKAGING.md)。
- 全部软件也可在 [GitHub 软件商店](https://3141156041-create.github.io/github-app-store/) 里一键下载。
- 支持作者（爱发电）：https://afdian.com/a/musediary

Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create) · MIT License
