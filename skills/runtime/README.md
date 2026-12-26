# Rover 的本地 Python

在 Windows 仓库根目录运行 `.\skills\rover.cmd test`。首次启动时，[启动器](../rover.cmd)用本机完整的 CPython 3.10+ 生成 `skills/runtime/python/`。查找顺序为环境变量 `ROVER_BOOTSTRAP_PYTHON` 指定的 python.exe、相邻 pengskills/runtime/python/python.exe、系统命令 python。若本机仅安装了启动器 py，可先用 `py -3 -ISB skills/runtime/bootstrap.py`。

构建过程不联网、不运行 pip、不会修改系统 Python。它将解释器、许可证、项目需要的扩展和压缩标准库打包到本地，验证导入和搜索路径后再启用。生成后整份工作目录可在兼容的 Windows 架构上移动，使用 `rover.cmd` 时不依赖原来的 Python。Git 忽略此运行时，重新克隆需要重新生成。

已在 Windows x64、CPython 3.14.11 验证，运行时约 12.25 MiB。当前选型、几何与网表校验、调试台和测试都只用标准库。精简版仅用于项目，省去开发头文件、第三方包、Tk、SQLite、HTTPS 扩展等。嘉立创客户端仍单独安装。要换 Python 版本或重建，先停止占用解释器的进程，移走旧的 `skills/runtime/python/`，再执行首次启动命令。

直接调用本地解释器可用 `.\skills\runtime\python\python.exe -IB -X utf8 skills/rover.py check`。其他系统用 `python3 -B skills/rover.py check`。
