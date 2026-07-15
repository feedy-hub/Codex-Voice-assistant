<div align="center">
  <img src="assets/readme-banner.png" alt="Codex Voice Assistant" width="100%">

  <p>
    <a href="https://github.com/feedy-hub/Codex-Voice-assistant/releases"><img alt="Version" src="https://img.shields.io/badge/version-2.1.2-6757E6"></a>
    <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4">
    <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
    <a href="plugins/codex-voice-brief/LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-2ea44f"></a>
    <img alt="Tests" src="https://img.shields.io/badge/tests-75%20passed-22c55e">
    <img alt="Privacy" src="https://img.shields.io/badge/default-local--first-0ea5e9">
    <img alt="Project type" src="https://img.shields.io/badge/project-community-8B5CF6">
  </p>

  <p>
    <a href="#快速开始">快速开始</a>
    · <a href="#核心能力">核心能力</a>
    · <a href="#安装">安装</a>
    · <a href="#自定义形象包">自定义形象</a>
    · <a href="#故障排查">故障排查</a>
    · <a href="README_EN.md">English</a>
  </p>
</div>

---

# Codex Voice Assistant

一个面向 Windows 的 Codex 社区插件：在 Codex 工作期间显示轻量桌面助手，并在任务结束后生成本地中文简报、播报结果、发送通知和归档记录。

> [!NOTE]
> 这是社区项目，与 OpenAI 没有隶属或官方背书关系。默认简报由本地规则生成；可以选择使用自定义 OpenAI-compatible API 对播报文字做有事实约束的精简。项目不包含原生语音输入、音色克隆或自动发送 Codex 指令。

## 快速开始

安装完成后，按以下六步即可开始使用：

1. 克隆仓库，或下载并完整解压 ZIP。
2. 双击 `install.cmd` 安装或升级插件。
3. 重启 Codex。
4. 在 Codex 中打开 `/hooks`，审核并信任 **Codex Voice Brief Avatar** 的 Hook。
5. 双击 `configure.cmd` 打开设置窗口，选择形象、语音和显示位置。
6. 运行 `test-avatar.cmd` 与 `test-voice.cmd` 验证形象和播报。

使用 Git 安装：

```powershell
git clone https://github.com/feedy-hub/Codex-Voice-assistant.git
cd Codex-Voice-assistant
.\install.cmd
```

Hook 定义在安装后或定义变化后都需要重新审核和信任；未信任时，助手不会接收 Codex 生命周期事件。

设置页首项是“启用 Codex Voice Brief 助手（总开关）”。关闭后会停止所有 Hook 副作用、待处理的播报与通知以及独立头像进程，同时保留语音、通知、形象等子设置，方便下次恢复。

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 桌面形象 | 显示空闲、思考、工作、测试、完成、失败和等待等状态。 |
| 本地简报 | 从 Codex 最终回复中提取完成情况、测试、风险和下一步，生成简洁中文简报。 |
| 可选智能精简 | 将不超过 2,000 字符的候选事实交给自定义云端小模型，并在本地校验事实编号和关键数字。 |
| 语音播报 | 默认使用 Edge Neural 中文音色；不可用时自动降级到 Windows SAPI。 |
| 状态气泡 | 以字幕气泡展示任务进度和结果，不阻塞 Codex。 |
| 系统通知 | 在任务完成时发送 Windows 通知。 |
| 自定义形象 | 导入 PNG/GIF 角色包，并为不同状态配置对应形象。 |
| 本地归档 | 将任务简报保存为 Markdown 和 JSON，便于回溯。 |

## 工作方式

```text
Codex 生命周期事件
SessionStart / UserPromptSubmit / PreToolUse / PostToolUse / Stop
                              ↓
                         本地 Hook
                    ┌─────────┴─────────┐
                    ↓                   ↓
              桌面状态文件          本地结构化简报
                    ↓                   ↓
               桌面助手进程       候选事实包 + 后台 Worker
                                        ↓
                              可选云端精简 → 本地校验
                                        ↓
                                   归档 + 通知 + TTS
```

Hook 会快速返回；形象渲染、通知和播报在独立本地进程中运行，不会占用 Codex 的任务回合。

## 安装

### 环境要求

- Windows 10 或 Windows 11
- Python 3.9 或更高版本，并安装 Tcl/Tk
- 支持插件和 Hook 的 Codex 桌面版

### 入口文件

| 文件 | 用途 |
| --- | --- |
| `install.cmd` | 安装或升级插件。 |
| `configure.cmd` | 打开图形化设置窗口。 |
| `start-avatar.cmd` | 启动或显示桌面助手。 |
| `test-avatar.cmd` | 轮流预览各个形象状态。 |
| `test-voice.cmd` | 测试形象、播报和通知。 |
| `uninstall.cmd` | 卸载插件，同时保留用户数据。 |

详细安装说明见 [README_INSTALL.md](README_INSTALL.md)。如需彻底删除配置、形象包和简报，可运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1 -RemoveData
```

## 常用操作

| 想做什么 | 操作方式 |
| --- | --- |
| 调整位置、缩放、透明度或语音 | 运行 `configure.cmd`。 |
| 完全关闭助手功能 | 在设置页关闭“启用 Codex Voice Brief 助手（总开关）”并保存。 |
| 永久关闭助手 | 右键桌面角色并选择“关闭助手并退出”；重新启用时运行 `configure.cmd`，打开总开关并保存。 |
| 查看设置与简报目录 | 在设置窗口中选择“打开数据目录”。 |
| 查看最近一次错误 | 打开 `%USERPROFILE%\.codex-voice-brief\logs\errors.log`。 |
| 暂时停止播报 | 在设置窗口关闭语音，或选择“禁用”引擎。 |
| 更换角色 | 在设置窗口导入 ZIP 角色包并点击“保存并应用”。 |

## 状态与桌面形象

| 状态 | 触发时机 |
| --- | --- |
| `idle` | Codex 会话启动或等待任务。 |
| `thinking` | 收到用户任务、读取文件或分析项目。 |
| `working` | 编辑文件、运行一般开发命令或调用项目工具。 |
| `testing` | 执行测试、构建、编译或 lint。 |
| `success` | 最终回复识别为成功完成。 |
| `failed` | 最终回复识别为失败，或任务仅部分完成。 |
| `waiting` | 无法可靠判断结果，或仍需用户决策。 |

气泡会优先展示当前 Hook 状态，完成后显示本地生成的任务简报。助手只读取 Codex 提供的 Hook 元数据和最终回复，不会控制或阻塞 Codex 工具。

## 自定义形象包

在设置窗口依次选择 **形象 → 导入 ZIP 角色包**。角色包必须包含：

- `avatar.json`
- 至少一张 `idle` 状态图片

支持 PNG、GIF、PPM 和 PGM。缺少其他状态图片时，会自动回退至 `working` 或 `idle`。仓库内附带可直接导入的示例：[examples/sample-avatar-pack.zip](examples/sample-avatar-pack.zip)。完整格式见 [CUSTOM_AVATAR_GUIDE.md](CUSTOM_AVATAR_GUIDE.md)。

## 配置与数据

所有用户数据均保存在插件目录之外，因此升级不会覆盖个人设置或角色包：

```text
%USERPROFILE%\.codex-voice-brief\
├── config.json
├── avatar-state.json
├── avatars\
├── briefs\YYYY-MM-DD\
├── logs\errors.log
└── marketplace\
```

简报归档默认为 Markdown 与 JSON。可在设置窗口关闭归档，或关闭原始最终回复的保存。

### 可选云端播报精简

在设置窗口打开 **简报优化**，填写 OpenAI-compatible API Base URL、模型名称和 API Key 环境变量名。API Key 本身不会写入 `config.json`。

```powershell
[Environment]::SetEnvironmentVariable(
  "CODEX_VOICE_BRIEF_API_KEY",
  "你的 API Key",
  "User"
)
```

重新启动 Codex 和桌面助手后生效。每次请求的候选事实包硬限制为 2,000 个字符；模型只能返回最终 `speech` 和引用的 `fact_ids`。本地会继续检查事实编号、数字、失败状态和危险内容。缺少配置、断网、超时或校验失败时，会立即使用本地规则播报。未缓存任务通常消耗约 600～1,200 Token。

## 隐私与网络

- 默认简报由本地规则生成，不会额外调用大模型。
- 只有主动启用“简报优化”后，候选事实包才会发送到用户配置的 API；完整对话、API Key、角色图片和本地路径不会作为该请求内容发送。
- 角色图片、用户配置和归档简报不会由本插件上传。
- Hook 仅处理 Codex 传入的生命周期事件和最终回复。
- Edge Neural TTS 可能需要网络；Edge 不可用时会使用 Windows SAPI 作为离线降级方案。
- 不要将 API Key、私人简报或用户数据提交到仓库。

## 故障排查

### 安装后没有反应

重启 Codex，打开 `/hooks`，确认当前 **Codex Voice Brief Avatar** Hook 已被审核和信任。

### 形象没有出现

运行 `test-avatar.cmd`。如果提示缺少 Tkinter，请重新安装 Python，并勾选 **Tcl/Tk and IDLE**。

### 没有声音

运行 `test-voice.cmd`，检查 Windows 输出设备和 Edge 网络可用性。必要时在设置中切换到 Windows SAPI。

### 升级后仍看到旧助手

先运行 `uninstall.cmd`，再重新安装。安装器通常会自动停止旧进程。

### 查看日志

```text
%USERPROFILE%\.codex-voice-brief\logs\errors.log
```

## 项目结构与测试

```text
.
├── plugins/codex-voice-brief/  # 插件清单、Hook、脚本和默认配置
├── examples/                   # 角色包模板与示例 ZIP
├── tests/                      # 75 项自动化测试
├── assets/                     # README 横幅等公开资产
├── install.ps1                 # 安装逻辑
└── configure.ps1               # 设置入口
```

运行测试：

```powershell
python -m unittest discover -s tests -q
```

当前版本的 75 项自动化测试覆盖简报提取、事实包约束、云端响应校验、缓存与降级、Hook 生命周期、形象状态、自定义角色包、TTS 降级、Windows 快捷键和安装包完整性。

## 贡献与许可

欢迎提交 Issue 或 Pull Request。提交前请保持 Windows 安装流程可用，运行完整测试，并避免提交 `__pycache__`、日志、用户配置、API Key 或私人简报。

本项目按 [MIT License](plugins/codex-voice-brief/LICENSE) 发布。
