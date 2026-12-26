# Rover 的本地 Python

新目录只需复制完整的 `skills/`，包括本地精简 Python 时请保持 Windows 架构兼容。在包含 skills 的目录运行 `.\skills\rover.cmd restore`。如果已有工程，改用 `.\skills\rover.cmd check`。迁移前可用 `.\skills\rover.cmd portable` 在空目录复建两块板，见[迁移指南](../rover-project/references/迁移.md)。

运行时缺失时，[启动器](../rover.cmd)用本机完整的 Windows CPython 3.10+ 生成 `skills/runtime/python/`。查找顺序为环境变量 `ROVER_BOOTSTRAP_PYTHON` 指定的 python.exe、相邻 pengskills/runtime/python/python.exe、PATH 中的 py 启动器（`py -3`）、系统命令 python。指定种子解释器时应包含 Lib、DLLs 与 LICENSE.txt，不能将其他项目的精简运行时当完整 Python 使用。

构建过程不联网、不运行 pip、不会修改系统 Python。它将解释器、许可证、项目需要的扩展和压缩标准库打包到本地，验证导入和搜索路径后再启用。生成后整份工作目录可在兼容的 Windows 架构上移动，使用 `rover.cmd` 时不依赖原来的 Python。Git 忽略此运行时，重新克隆需要重新生成。

已在 Windows x64、CPython 3.14.11 验证，运行时约 12.25 MiB。当前选型、几何与网表校验、调试台和测试都只用标准库。精简版仅用于项目，省去开发头文件、第三方包、Tk、SQLite、HTTPS 扩展等。嘉立创客户端仍单独安装。要换 Python 版本或重建，先停止占用解释器的进程，移走旧的 `skills/runtime/python/`，再执行首次启动命令。

直接调用本地解释器可用 `.\skills\runtime\python\python.exe -IB -X utf8 skills/rover.py check`。其他系统用 `python3 -IB -X utf8 skills/rover.py check`。
