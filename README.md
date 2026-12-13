# SoundConnect for Windows

索尼耳机（WH-1000XM6 / XM5）的 Windows 端控制程序。官方 **Sound Connect** 只有 Android / iOS
版本，本项目直接通过蓝牙 **Classic RFCOMM** 连接耳机的 Sony 私有 Tandem v2 协议，
在 Windows 上实现电量、降噪 / 环境音、等化器、播放控制、DSEE 等设置。
无边框毛玻璃界面（深色 / 浅色 / 跟随系统），首页按耳机实际返回的型号与颜色显示官方产品图。

![Sound Connect for Windows](docs/screenshots/home.png)

## 功能

- 自动发现已配对并已连接的 Sony 耳机（也可手动指定 MAC）
- 电量 / 充电状态（充电中、已充满）
- 降噪 / 环境音 / 关闭三种状态，环境音强度 1–20
- 专注人声（Voice Focus）
- XM6 自动环境音与灵敏度
- 10 段等化器（XM6）读写，内置预设与手动 / 自定义槽
- 固件版本与机身颜色识别
- 播放 / 暂停 / 上一曲 / 下一曲、耳机音量
- 摘戴自动播放、Speak-to-Chat、DSEE
- Table 2 语音提示音量（五档，读写后回读确认）
- 官方 App 未暴露的只读项：连接模式、BGM 模式、头部手势、语音助手、多点连接设备列表
- 图形界面（PySide6）+ 命令行（`--cli`，支持 `--json` 便于脚本调用）

### 界面

- 无系统标题栏，自绘标题栏（可拖动、双击最大化、一键切主题）
- 深色 / 浅色 / 跟随系统三种外观，侧边栏左下可直接切换，选择会记住
- 卡片与侧边栏均为毛玻璃：实时模糊背景、高光上沿、柔和投影
- 侧边栏按钮为液态玻璃：平时近乎全透明、边缘有折射；按下像果冻一样压扁并回弹
- 耳机模型在连接成功后从下方缓缓升起并微微旋转，由虚到实，再缓慢浮动

| 等化器 | 更多功能 |
|---|---|
| ![EQ](docs/screenshots/eq.png) | ![更多功能](docs/screenshots/features.png) |

| 声音控制 | 设备与日志 |
|---|---|
| ![声音控制](docs/screenshots/noise.png) | ![日志](docs/screenshots/log.png) |

## 运行

### 直接用打包好的 exe

从 [Releases](../../releases) 下载 `SoundConnect.exe`，双击运行。

> **路径要求**：PyInstaller onefile 版本在含中文（非 ASCII）的目录下解包会失败
> （`Could not create temporary directory`）。请放在纯英文路径，例如 `C:\SoundConnectApp\`。
> 如果必须放在中文目录，请使用目录版（`SoundConnect-onedir.zip`）。

### 从源码运行

```powershell
python -m pip install -r requirements.txt
python main.py
```

需要 Python 3.10+（开发环境为 3.14）与 Windows 10/11，耳机须先在系统设置中完成配对并连接。

### 命令行

```powershell
python main.py --cli                 # 查看型号 / 电量 / 降噪 / EQ
python main.py --cli --json          # JSON 输出
python main.py --cli --set-mode nc   # 降噪
python main.py --cli --set-mode ambient --level 14
python main.py --cli --set-mode off
python main.py --cli --eq-preset 0xA1
python main.py --cli --address AA:BB:CC:DD:EE:FF   # 指定设备
```

## 构建

```powershell
python -m pip install pyinstaller
.\build.ps1        # 单文件 -> build_dist\SoundConnect.exe
.\build_onedir.ps1 # 目录版 -> build_dist_onedir\SoundConnect\
```

## 协议

逆向自官方 APK（`soundconnect.apk` 13-0-2）+ 实机验证，完整笔记见
[`开发文档/协议笔记.md`](开发文档/协议笔记.md)。要点：

| 项 | 值 |
|---|---|
| 传输 | RFCOMM，服务 UUID `956C7B26-D49A-4BA8-B03F-B17D393CB6E2`（V2） |
| 帧 | `3E \| type \| seq \| len(4,BE) \| payload \| sum8 \| 3C`，`3C/3D/3E` 转义为 `3D 2C/2D/2E` |
| 初始化 | `00 00` → `01 00 03 00 30 32 00 00`（连接后等约 0.5s） |
| 电量 | `22 00` → `23 00 <电量> <充电状态>` |
| 降噪 | 查询 `66 <subtype>`；写入 `68 <subtype> 01 ...` |
| 等化器 | 查询 `56 00` → `57 00 ...`；写入 `58 00/04 ...` |

## 已知限制

- 已在 **WH-1000XM6**（协议回复 `30 32`）上完整实测；XM5 的 6 段 EQ 分支已实现但未实机验证。
- XM4 及更早的 **V1 协议已接入但未经实机验证**（电量 `10 00`、降噪 `66 02` 含风噪减低、EQ `56 01`）。
  依据公开协议资料与 Gadgetbridge 测试向量实现，期待 V1 用户反馈。
- 固件更新未实现。官方 3.1.5 升级包为 secureboot 加密，密钥在耳机主控侧，第三方无法解密；
  XM6 走 MTK/Airoha FOTA 而非 Tandem FOTA，刷写链路未实机验证，因此本项目**只提供检查与设置，不刷机**。
- 按键 / 触摸自定义未实现：XM6 能力表未声明 `ASSIGNABLE_SETTING`，`F6 03` 的回复每次都变，无法解析。
- 音频编解码（`14 02`）在 XM6 上不响应，界面会显示「耳机未响应」。
- 自动关机在 XM6 上写入后读回不变，暂未提供该开关（已知 `0x10` 实为「取下耳机后关闭」，真关闭是 `0x11`）。
- 同一时间只能有一个进程持有 RFCOMM 连接，残留实例会导致 `WSA 10048`。

## 免责声明

非官方项目，与 Sony 无任何关联。协议信息来自对官方客户端的协议分析与自有设备的实测，
仅供学习与个人使用；请自行承担使用风险。

---

### English

Unofficial Windows client for Sony headphones (Sound Connect ships only on Android/iOS).
Talks to the Sony **Tandem v2** protocol over Bluetooth Classic **RFCOMM**, providing
battery status, ANC / ambient sound control (with voice focus and auto-ambient on XM6),
and a 10-band equalizer, via a frameless frosted-glass PySide6 GUI (dark / light / system)
or a scriptable `--cli` / `--json` mode. It also reads settings the official app never
surfaces: connection mode, BGM mode, head gesture, voice assistant and the multipoint list.
Firmware updates are intentionally not implemented. Tested on WH-1000XM6. Not affiliated with Sony.

