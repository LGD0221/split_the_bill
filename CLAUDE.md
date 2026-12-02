# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

**Conda 环境**：

```powershell
conda env create -f environment.yml
conda activate split_the_bill
conda env update -f environment.yml --prune  # 更新已有环境
```

**运行测试**：

```powershell
python -m unittest discover -s tests -v
```

**运行应用**：

```powershell
python scripts\split_the_bill.py                          # CLI
python scripts\split_the_bill.py --algorithm max-centered # CLI（旧算法）
python scripts\flet_app.py                                 # Flet 跨平台 GUI（主力）
python scripts\gui_app.py                                  # Tkinter 旧桌面 GUI（回退用）
```

**构建打包**：

```powershell
python scripts\build_flet.py windows                       # Flet Windows 桌面
python scripts\build_flet.py apk                           # Flet Android APK
python scripts\build_flet.py ipa                           # Flet iOS（需 macOS）
pyinstaller --clean --noconfirm split_the_bill_cli.spec    # CLI 一文件夹打包
pyinstaller --clean --noconfirm split_the_bill_gui.spec    # Tkinter 一文件夹打包
```

- 不要直接跑 `flet build ...`，始终用 `scripts/build_flet.py` — 它会处理缓存路径、代理、symlink 校验等。
- 构建需 Windows Developer Mode（提供 symlink 支持）。APK 构建失败后重试前先杀残留的 `python.exe` / `java.exe` 进程。

## Architecture

```
scripts/
├── core.py              # 算法选择 + 分账计算入口
├── models.py            # 数据模型（Person, Payment, SplitResult）+ 金额解析/格式化
├── storage.py           # JSON 账单的读写（版本化格式）
├── algorithms/
│   ├── __init__.py      # 导出 DebtMatcher, MaxCentered
│   ├── debt_matcher.py  # 默认算法 — 债务人/债权人贪心匹配
│   └── max_centered.py  # 旧算法 — 以付款最多者为中心结算
├── split_the_bill.py    # CLI entrypoint
├── flet_app.py          # Flet 跨平台 GUI（主力）
├── gui_app.py           # Tkinter 旧桌面 GUI
└── build_flet.py        # Flet 构建脚本（管理缓存、代理、Android SDK）
tests/
├── test_split_the_bill.py       # 核心逻辑 + CLI 集成测试
└── test_flet_app_compat.py      # Flet API 兼容性静态检查（AST）
.split_the_bill_build_root       # 可选的构建缓存根目录配置
split_the_bill_cli.spec          # PyInstaller CLI 构建配置
split_the_bill_gui.spec          # PyInstaller GUI 构建配置
```

### 数据流

用户输入 → `models.py` 解析（金额转为整数分）→ `core.py` 按权重分配应付额 → 算法 `run()` 生成 `list[Payment]` → `SplitResult`。

### 关键设计决策

- **金额全程用整数分**，禁止用 float。`Decimal` 仅用于解析和展示，计算后立即转 int。
- 默认算法 `DebtMatcher` 是贪心匹配：将债务人和债权人分别排序后两两抵消，生成最少笔数的转账方案。
- Flet 版本的编辑器有 "未保存更改" 防护 — `_editor_has_unsaved_changes()` 在打开/保存/计算/切换参与者前被调用，阻止丢失编辑。
- Flet 版本支持结果展开模式：点击计算后输入区收起到顶部，结果显示区扩大占满屏幕，提供"返回编辑"按钮退出。
- 构建脚本通过 `SPLIT_THE_BILL_BUILD_ROOT` 环境变量或 `--build-root` 参数将 Flutter/Flet 缓存定向到指定磁盘。

### Flet API 版本约定（0.84.0）

- 用 `page.services.append(...)` 注册 FilePicker（非 `page.register_service(...)`）。
- 按钮内容用第一个位置参数传递（非 `text=` 关键字）。
- 用 `ft.Alignment.CENTER`（非 `ft.alignment.center`）。
- `flet_app.py` 的启动异常处理会将回溯写到 `%TEMP%\split_the_bill_flet_startup.log`。

## 开发规则

- 修改计算逻辑时，确保 `tests/test_split_the_bill.py` 和 README 示例同步更新。
- 不要向仓库提交 `build/`、`dist/`、`release/`、`__pycache__/`。

## 语言

用户偏好用中文沟通。
