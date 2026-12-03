# split_the_bill
Split The Bill 是一个智能分账系统，帮助朋友、同事或舍友等在已各自支付一部分的费用的集体消费后公平、快速地分摊费用。系统支持多人参与、多笔支付记录和权重分配，确保每个人根据实际情况支付合理的金额。

## 下载

从 [Releases](https://github.com/LGD0221/split_the_bill/releases) 获取：
- `split_the_bill.apk`：Android 版，安装时需允许“安装未知来源应用”。
- `split_the_bill_flet_windows_x64.zip`：Windows 版（推荐），解压后运行 `split_the_bill.exe`。
- `split_the_bill_gui_windows_x64.zip`：Windows 旧 Tkinter 版。
- `split_the_bill_cli_windows_x64.zip`：Windows 命令行版。

分支说明：`master` 为当前 Flet 版本，旧版代码保留在 `legacy` 分支。

## 功能特点

- **多人分账**：支持任意人数参与分账
- **权重分配**：可根据消费情况设置不同权重（如食量不同）
- **多笔支付**：每人可输入多笔已支付金额
- **智能结算**：默认使用债务匹配算法生成直接转账方案
- **旧算法保留**：`max-centered` 作为兼容选项继续保留
- **跨平台界面**：Flet 版本支持 Windows、Android，并保留 iOS 构建路径
- **清晰展示**：详细展示每人应付金额及转账方案

## 使用说明

### 运行环境
- Python 3.11（推荐）
- 主界面使用 `Flet 0.84.0`。
- 旧桌面版使用 Python 标准库 `tkinter`。部分 Linux 发行版需要额外安装 `python3-tk`。
- 推荐使用 conda 环境 `split_the_bill`，见 `environment.yml`。
- 在 Windows 上构建 Flet Windows/APK 包时，需要系统具备 symlink 能力；最直接的方式是开启 Developer Mode。

创建环境：
```bash
conda env create -f environment.yml
conda activate split_the_bill
```

已有环境时更新：
```bash
conda env update -f environment.yml --prune
conda activate split_the_bill
```

### 使用步骤
1. 运行命令行程序：
   ```bash
   python scripts/split_the_bill.py
   ```
   如需使用旧的 `max-centered` 算法：
   ```bash
   python scripts/split_the_bill.py --algorithm max-centered
   ```
2. 输入总人数
3. 为每个参与者输入：
   - 姓名（必填）
   - 已支付的金额（多笔金额用空格分隔）
   - 权重（默认为1，按实际需求调整）
4. 系统自动计算并显示：
   - 总消费金额
   - 每人应付金额
   - 最优转账方案

### Flet跨平台界面
运行现代跨平台界面：
```bash
python scripts/flet_app.py
```

Flet 版支持：
- 添加、编辑、删除参与者
- 切换 `debt-matcher` 和 `max-centered` 算法
- 预览转账方案并复制结果
- 保存和载入 JSON 账单

### 旧Tkinter桌面版
如需回退到旧桌面界面：
```bash
python scripts/gui_app.py
```

旧桌面版支持：
- 添加、编辑、删除参与者
- 切换 `debt-matcher` 和 `max-centered` 算法
- 预览转账方案并复制结果
- 保存和载入 JSON 账单

### JSON账单
桌面版保存的账单格式示例：
```json
{
  "version": 1,
  "algorithm": "debt-matcher",
  "people": [
    {
      "name": "Alice",
      "accounts": ["100.00", "50.00"],
      "weight": "1.5"
    }
  ]
}
```

### 测试
运行自动化测试：
```bash
python -m unittest discover -s tests -v
```

### 打包
推荐使用项目内构建脚本。它会把 Flutter/Flet 的下载缓存和临时目录固定到项目下的 `.flet_build_home/`、`.flet_tmp/`，避免占用系统盘，并在 Windows 上先检查 symlink 支持。

如果需要走代理，先设置 `HTTP_PROXY` / `HTTPS_PROXY` 后再运行构建脚本即可；脚本会自动把代理继续传给 Java / Gradle。在 Windows 上还会额外启用 `Windows-ROOT` 证书库和 `TLSv1.2` 选项，减少 Gradle 走代理时的握手问题。

Flet Windows 版本：
```bash
python scripts/build_flet.py windows
```

Flet Android APK：
```bash
python scripts/build_flet.py apk
```

Flet Windows / Android 图标资源放在 `scripts/assets/`：
- `icon.png`：通用主图标
- `icon_android.png`：Android 专用图标
- `icon_windows.png`：Windows 专用 PNG 图标
- `icon_windows.ico`：Windows 专用 ICO，优先用于桌面图标和 PyInstaller

不要直接修改 `scripts/build/flutter/` 下生成出来的图标文件；下次构建会被覆盖。

Flet iOS IPA：
```bash
python scripts/build_flet.py ipa
```

如果需要把 Flet / Flutter / Gradle 构建缓存移动到其他盘符，可以设置 `SPLIT_THE_BILL_BUILD_ROOT`，例如放到 `S:`：
```powershell
$env:SPLIT_THE_BILL_BUILD_ROOT = 'S:\split_the_bill_build'
python scripts\build_flet.py apk
```

也可以直接传参：
```powershell
python scripts\build_flet.py apk --build-root S:\split_the_bill_build
```

如需永久生效，可以使用 `setx`：
```powershell
setx SPLIT_THE_BILL_BUILD_ROOT S:\split_the_bill_build
```

如果希望为当前仓库长期固定一个默认构建缓存位置，也可以在项目根目录写入 `.split_the_bill_build_root` 文件，内容为目标绝对路径。该文件已默认加入 `.gitignore`，适合作为本机本仓库的私有配置。

构建脚本会显式设置 `GRADLE_USER_HOME`，避免 Gradle 再写回 `C:\Users\<你的用户名>\.gradle`。

iOS 打包需要 macOS、Xcode 和 Apple 签名环境。Android 打包需要 Android SDK/Flutter 工具链可用；如果在 Windows 上构建 APK，同样需要 Developer Mode 提供 symlink 支持。

指定版本号（Release 构建使用）：
```bash
python scripts/build_flet.py apk --build-version 1.1.0 --build-number 2
```
其他参数：`--output-dir` 指定输出目录，`--run-flutter-doctor` 运行 Flutter doctor。

### 常见构建问题
- 首次构建会下载 Flutter、JDK、Android SDK 和 Gradle，若下载被重置（0 字节文件），可删除空文件重试，或复用旧的 `.flet_build_home` 缓存。
- Flutter 压缩包含超长路径，`--build-root` 请用短路径（如 `E:\sb`），避免触发 Windows 260 字符限制。
- Windows 构建最后的安装步骤若报找不到 `vcruntime140_1.dll`，是 VS 自带 32 位 CMake 导致，可改用 64 位 CMake（`pip install cmake`）手动执行 `cmake -DBUILD_TYPE=Release -P cmake_install.cmake`。

如需直接调用 Flet CLI，也可以继续使用：
```bash
flet build windows scripts --module-name flet_app --project split_the_bill --product "Split The Bill" --org com.splitbill
flet build apk scripts --module-name flet_app --project split_the_bill --product "Split The Bill" --org com.splitbill
flet build ipa scripts --module-name flet_app --project split_the_bill --product "Split The Bill" --org com.splitbill
```

命令行版本（PyInstaller）：
```bash
pyinstaller --clean --noconfirm split_the_bill_cli.spec
```

旧Tkinter桌面版本（PyInstaller）：
```bash
pyinstaller --clean --noconfirm split_the_bill_gui.spec
```

### 示例输入
```
请输入总人数：3

第1人
请输入姓名：Alice
请输入金额，多项用空格分隔：100 50
请输入权重，留空为1：1.5

第2人
请输入姓名：Bob
请输入金额，多项用空格分隔：80
请输入权重，留空为1：1

第3人
请输入姓名：Charlie
请输入金额，多项用空格分隔：70
请输入权重，留空为1：0.5
```

### 示例输出
```
总金额300.00元
Alice需支付150.00元
Bob需支付100.00元
Charlie需支付50.00元

转账方案：
Bob向Charlie转账20.00元
```

## 算法说明

系统使用基于权重的公平分账算法：
1. 计算总消费金额
2. 根据权重比例计算每人应付金额
3. 默认使用债务人/债权人匹配算法，直接生成转账方案。
4. `max-centered` 作为旧算法保留，可用于兼容旧行为。

权重说明：权重越高表示应承担更多费用，例如：
- 食量大的人权重设为1.5
- 普通消费权重设为1.0
- 食量小的人权重设为0.5


## 贡献与改进
欢迎提出改进建议！如有任何问题或功能需求，请在issue中提出。
