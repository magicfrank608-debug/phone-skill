# Phone Skill

Install the phone folder, then ask Codex **“Initialize my Phone environment.”** The installer sets up host dependencies without connecting to your device. Explicitly select Phone for USB device tasks.

## 快速开始

1. 下载 [phone-v1.2.2.zip](https://github.com/ya-hu666/phone-skill/releases/download/v1.2.2/phone-v1.2.2.zip)，将其中的 phone 文件夹放入 Codex 技能目录（默认 ~/.codex/skills）。更新前可备份旧版本。也可以安装本仓库的 phone 子目录。
2. 让 Codex 加载新技能。如果当前对话仍使用旧版，请新开会话。
3. 直接说 **“帮我初始化 Phone 环境”**。不需要插手机。首次运行需联网，完成后 Codex 会说明哪些组件可用。

默认初始化是完整安装。AI 会运行 `init.ps1`（Windows）或 `sh ./init.sh`（macOS/Linux），自动配置基础 Phone、scrcpy、Mobile MCP、SkyPhone 和所需运行时，再读取 `checks` 与 `issues` 验证结果。只有明确说“只装基础版”时才使用 `--base`。

首次调用 Phone 真机功能时，AI 会先检查运行环境。如果尚未初始化或基础依赖缺失，会提示“这是第一次使用 Phone，需要安装完整电脑环境，现在初始化吗？”，得到同意后才安装。已经明确要求初始化时会直接执行完整安装。

只需要基础功能时说“帮我初始化 Phone 环境，只装基础版”。初始化命令可重复执行。它不会连接手机、读取账号、注册全局 MCP 或修改系统 PATH。连接手机是独立步骤，需要在技能选择器里显式选择 Phone。

## 安装了什么

- 默认目录为 ~/.codex/phone-mcp-runtime。优先复用可用的 Python 3.10+，独立虚拟环境位于 env。没有合适解释器时，用校验过 SHA-256 的 uv 引导安装 Python 3.12。
- 基础版用 pip 安装 Pillow、UIAutomator2 和 adbutils。优先复用现有 ADB，否则尝试 adbutils 附带的 ADB。若平台缺少可用二进制文件，可安装 Android SDK Platform-Tools 并指定 PHONE_ADB。
- 完整版还检查 scrcpy、Mobile MCP 和 SkyPhone 实时引擎，缺少时尝试安装 scrcpy 5.1、Mobile MCP 1.0.22、SkyPhone v0.3.1 及其所需的 Node.js。所有下载包固定 SHA-256。优先使用现有 Node.js 20+ 和 npm。下载的 Node.js 24.19.0 和 scrcpy 压缩包使用固定的 SHA-256 校验。npm 按锁文件安装并禁用安装脚本。增强组件安装失败会输出原因，保留基础功能。
- Windows 使用 PowerShell。macOS 和 Linux 在没有 Python 时还需 curl、tar、sha256sum 或 shasum。可用下载包因系统和架构而异。Linux ARM64 请自行提供 scrcpy 或使用系统录屏。

### 手动运行与排错

从 phone 文件夹运行 Windows 的 ./init.ps1，或在 macOS、Linux 运行 sh ./init.sh。只装基础版时附加 --base。已有合适 Python 的用户也可运行 python -B -X utf8 scripts/init.py。

完成后输出的 JSON 中，python 是运行时解释器，checks 是依赖发现结果，issues 记录增强组件的安装问题。用输出的解释器执行 scripts/session.py --check --json 可离线检查。缺失基础组件时初始化返回非零状态。检查不代表 USB 连接或具体设备能力。

## 统一控制模式

Phone Skill 只有一个入口，内部按任务选择两种模式。默认使用本地模式，提供 UIAutomator2、ADB、工作资料识别、截图、录屏和结果验证。只有需要连续点击、滑动、持续画面反馈或视觉模型参与时，才通过同一个 `Phone` 会话调用 SkyPhone 的直接 MCP 工具。

实时直接 MCP 不需要 Skydive 登录。只有在用户明确同意上传屏幕并要求实时 AI 控制时，才启动 Skydive。Skydive 额度和权限不可用时仍可使用本地模式和 SkyPhone 直接 MCP。初始化不会导入账号凭据，也不会修改全局 MCP 配置。

```python
from phone import Phone
from realtime import start_skydive

p = Phone()
with p.realtime(idle_secs=5) as live:
    live.call("launch_app", app="settings")
    live.call("tap", x=200, y=400)

# 只有用户明确授权屏幕上传时才调用
start_skydive(p, "检查显示设置", 60, approved=True)
```

连接实时模式前不要并发使用 UIAutomator2。实时模式退出后再使用 `p.ui`。动作失败不会自动重放。

### 真机测速基准

在 Android 16 nubia NX769J 真机和 USB 完整环境上，用相同任务“打开系统设置、截图、返回桌面”各测试 3 轮。Phone 本地模式中位总耗时为 **719.5 ms**，SkyPhone 实时模式为 **2834.8 ms**，本地模式约快 3.9 倍。这个结果用于默认决策参考，具体耗时会随设备、网络和任务变化。

## 使用

在手机上启用 USB 调试，仅授权可信电脑。在 Codex 技能选择器里显式选择 Phone，并说明本次任务。例如：

> 确认当前应用属于哪个用户空间。只读检查，不切换应用。

手动调试时，在 phone 目录用初始化输出的解释器替换下面的 python，执行以下命令。连接多台设备时加 --serial 和目标序列号。如果 ADB 无法确认 USB 传输，请只保留目标设备。

~~~sh
python -X utf8 -i scripts/session.py
~~~

~~~python
print(p.users())
print(p.focus())
~~~

一次会话只处理一项任务。用 exit() 退出。更多操作示例见 [SKILL.md](phone/SKILL.md)。

## 没有 Mobile MCP 和 scrcpy 也能用吗？

可以。基础安装会配置 Python 依赖并查找 ADB。完整安装会把 SkyPhone 作为同一个 Phone Skill 的内部实时引擎安装到独立运行目录。首次使用 UIAutomator2 时可能在手机上部署辅助服务。

| 操作 | 基础安装 | 可选增强 |
| --- | --- | --- |
| 读取控件、检查前台、截图 | UIAutomator2 和 ADB | 无需额外工具 |
| 预览点击 | ADB input tap | 装好 Mobile MCP 后优先调用它 |
| 简单英文输入 | 确认焦点后用 p.type_ascii("test-42") | p.mcp() 专用调用需要 Mobile MCP |
| 静音录屏 | 设备支持 screenrecord 时可录 MP4，1–180 整秒 | 有 scrcpy 时优先使用，最长 600 整秒 |

简单输入只接收 1–256 个英文字母、数字或 ._@/+:-，不按回车。不要用命令行传入密码和令牌。手机系统录屏会临时写入 /data/local/tmp，再传回电脑并尝试清理。请保持 USB 连接，断连后按报错所示路径核实残留。录屏可能采用可变帧率。

### 可选安装

- SkyPhone v0.3.1 是 Phone 的内部实时引擎，不会注册第二个 Skill。直接 MCP 不需要登录。初始化时会校验官方 Release 的 SHA-256。
- Mobile MCP 需要 Node.js 20+。在运行时目录执行 npm install @mobilenext/mobile-mcp@1.0.22，或将 PHONE_MCP_SERVER 指向本地 JS 入口。可用 PHONE_NODE 指定 Node。
- scrcpy 需支持 --no-window 和 --time-limit。安装后加入 PATH 或设置 PHONE_SCRCPY 指向可执行文件。
- 若已安装但不兼容，可在启动前将 PHONE_MCP_SERVER 或 PHONE_SCRCPY 设为 off，分别禁用。--check 只探测路径与模块，不保证设备支持。操作报错后不会自动重放。

PHONE_RUNTIME 可覆盖运行时目录，默认位于 CODEX_HOME 下的 phone-mcp-runtime。未设置 CODEX_HOME 时使用 ~/.codex。运行时目录的 adb.path 可保存本地 ADB 路径，优先级低于 PHONE_ADB。也支持 ANDROID_HOME 和 ANDROID_SDK_ROOT。

预览仅检查前台窗口、屏幕尺寸、时间和画面差异，无法保证识别所有弹窗。手机操作会占用前台，截图可能包含私人内容。请勿提交截图、日志或本机配置。

## 实现参考与测试

统一 Phone Skill 将 SkyPhone 作为内部实时引擎。Phone 的分项检查和可选工具校验参考了 SkyPhone 的 [doctor](https://github.com/qybaihe/skyphone/blob/756ea8fd311231866dc50978e44a2fcfd2a7abcf/src/doctor.rs) 与 [scrcpy 服务校验](https://github.com/qybaihe/skyphone/blob/756ea8fd311231866dc50978e44a2fcfd2a7abcf/src/scrcpy/mod.rs#L191-L264)。本版把 SkyPhone 与本地 Phone 合并为同一 Skill。初始化只安装程序和依赖，不连接设备、不登录账号、不建立实时屏幕传输。

在仓库根目录用运行时解释器执行 python -B -X utf8 -m unittest discover -s tests。35 项离线测试覆盖初始化、可选组件失败、设备选择、预览操作、录屏和 SkyPhone 统一入口。Windows x64 已在独立目录验证基础安装、完整安装与重复执行。未在 macOS、Linux 或 ARM64 主机上实测。自然语言触发取决于宿主加载和匹配技能的能力，若未匹配可显式选择 Phone 再发送初始化请求。

此前在 Windows 和 Android 16 USB 真机上验证过前台查询、控件读取、ADB 和 Mobile MCP 点击、系统录屏及 scrcpy 录屏。不同厂商的安全窗口和工作资料可能限制控件读取或截图。
