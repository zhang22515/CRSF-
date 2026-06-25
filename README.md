# ELRS CRSF 串口解析助手

一个用于 Windows 桌面的 ELRS / CRSF 串口通道解析工具。它可以从接收机 CRSF TX 信号读取串口数据，实时解析 `0x16 RC Channels Packed` 帧，并显示 16 个遥控通道的原始 ticks、微秒值、百分比和电平条。

## 功能特性

- 实时读取 CRSF 串口数据，默认波特率 `420000`
- 支持解析 16 路 RC 通道 packed payload
- 显示 ticks、microseconds、percentage 和可视化电平
- 统计有效帧、通道帧、FPS、CRC 错误和丢弃字节
- 内置中文和英文界面
- 提供协议解析单元测试
- 可通过 PyInstaller 打包为单文件 Windows EXE

## 硬件连接

1. 将 ELRS 接收机的 CRSF TX 接到 USB-TTL 转接器的 RX。
2. 将接收机 GND 和 USB-TTL GND 共地。
3. 接收机串口协议保持 CRSF。
4. CRSF 通常是 3.3 V 电平，请不要直接接到只支持 5 V 的串口接口。

如果接收机配置为反相 CRSF，需要使用支持反相信号读取的硬件或转接方式。

## 快速开始

```powershell
git clone https://github.com/zhang22515/CRSF-.git
cd CRSF-
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m elrs_crsf_parser.app
```

打开程序后，选择语言、串口和波特率，点击连接即可开始读取。

## 打包 EXE

项目提供了 Windows 打包脚本：

```powershell
.\build.ps1
```

脚本会创建虚拟环境、安装依赖、运行测试，并使用 PyInstaller 生成：

```text
dist\ELRS_CRSF_Parser.exe
```

`build/`、`dist/`、`.venv/` 和 `__pycache__/` 都是生成物，不提交到 Git 仓库。

## 开发与测试

运行全部测试：

```powershell
.\run_tests.ps1
```

或者手动指定源码路径：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -p "test_*.py" -v
```

核心解析逻辑位于：

- `src/elrs_crsf_parser/crsf.py`
- `src/elrs_crsf_parser/app.py`

## 当前限制

- 当前版本只解析 CRSF `0x16 RC Channels Packed` 通道帧。
- 本工具只做串口读取和解析，不负责配置接收机。接收机参数请使用 ExpressLRS Lua 脚本或 WebUI。
- Windows EXE 由本地 PyInstaller 构建生成，仓库默认只保存源码。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
