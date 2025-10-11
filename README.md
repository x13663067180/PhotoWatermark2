PhotoWatermark2 - 打包说明

目标：在 Windows 下将现有 Python 项目打包为单文件 exe（基于 PyInstaller）。

先决条件
- 已安装 Python 3.8+（建议使用与你的 conda/env 中相同的解释器）
- Git / 代码已在本地

步骤（PowerShell）：
1. 打开 PowerShell，切换到项目根目录（包含 main.py）：
   cd "D:\研究生文件汇总\研一上\大语言模型辅助软件工程\第二次作业\PhotoWatermark2"

2. （可选）查看并编辑 `requirements.txt`，确保包含应用运行所需依赖。

3. 运行自动打包脚本：
   .\build_exe.ps1

脚本说明：
- 脚本会在项目下创建 `.venv_pack` 虚拟环境，安装 `requirements.txt` 中的依赖（PyQt5、Pillow、pyinstaller）并使用 PyInstaller 以 `main.py` 为入口生成单文件 Windows exe，输出在 `dist\PhotoWatermark2.exe`。

手动打包（可选）
- 在已有虚拟环境中手动安装依赖：
  python -m pip install -r requirements.txt
- 然后运行：
  pyinstaller --onefile --windowed --name PhotoWatermark2 main.py

注意事项与调试
- PyQt5 在打包时有时需要包含某些额外的动态库或插件（platforms、imageformats）。如果运行 exe 报错有关缺少 Qt 平台插件（例如 "Could not load the Qt platform plugin \"windows\""），请在 spec 文件中添加额外数据或将生成的 `dist` 目录中的 `platforms` 文件夹一起打包。
- 若要生成控制台窗口以输出日志，请移除 `--windowed` 选项。

如果你希望我现在在本机（由我控制的终端）运行打包脚本并把输出粘回来，请允许我执行打包；否则请在本地运行上面的 PowerShell 脚本。