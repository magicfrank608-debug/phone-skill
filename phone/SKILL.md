---
name: phone
description: "用户说“帮我初始化 Phone 环境”、安装或检查 Phone 依赖时使用。用户显式选择 Phone 时，还可通过 USB 操作 Android 真机、截图和验证界面。实时模式由同一个 Skill 调用 SkyPhone，不注册第二个 Skill。"
---

## 初始化电脑环境

用户明确要求初始化 Phone 环境时，可由自然语言触发，不要求连接手机。以本文件所在目录为工作目录，执行对应入口，不使用全局 pip 或全局 MCP。脚本会联网安装缺失的依赖并复用已有运行环境。用户只要求基础版时加 --base。

- Windows 用 PowerShell 执行 ./init.ps1。若脚本策略限制且已有 Python 3.10+，可用 python -B -X utf8 scripts/init.py。
- macOS 或 Linux 用 sh ./init.sh。

等待完成。读取最后输出的 JSON，报告 python 路径、checks 和 issues。基础组件失败时排查具体错误，可重复执行同一命令；增强组件失败时说明可用的替代功能。只检查环境时，在已有运行环境下执行 scripts/session.py --check --json，不安装。初始化和检查到此为止，不运行交互会话、不启动 ADB 服务、不访问手机、不导入账号。

### AI 完整安装流程

用户只说“初始化 Phone 环境”时，默认执行完整安装，不附加 `--base`。AI 应按当前操作系统运行 `init.ps1` 或 `init.sh`，等待命令结束后解析最后一行 JSON。确认 `checks` 中的 `adb`、`Pillow`、`uiautomator2`、`Mobile MCP`、`scrcpy` 和 `SkyPhone realtime` 状态，并报告 `issues` 中的失败项。

如果增强组件失败，先根据 `issues` 排查网络、平台架构或已有环境变量，再重试同一初始化命令。重试仍失败时保留基础 Phone 能力，并明确说明缺少哪些功能。不要把 `--base` 当成默认恢复方案，也不要把可选组件的失败伪装成完整安装成功。初始化完成后可用输出中的 Python 执行 `scripts/session.py --check --json` 做一次独立验证。该流程只配置电脑，不连接手机、不登录 SkyPhone、不导入账号凭据。

### 首次调用提示

在收到 Phone 真机任务或其他需要 Phone API 的请求时，先执行 `scripts/session.py --check --json`。如果运行时不存在或基础检查失败，先向用户显示提示：“这是第一次使用 Phone，需要安装完整电脑环境（ADB、UIAutomator2、Mobile MCP、scrcpy 和 SkyPhone）。现在初始化吗？” 等待用户同意后运行完整初始化。用户已经说“初始化 Phone 环境”时直接执行，不重复询问。初始化提示不连接手机、不读取手机内容。

## 统一模式选择

Phone 保留两种模式，入口和设备校验一致。默认先使用本地模式，只有任务本身需要连续视觉交互时才切换到 SkyPhone。

- **本地模式**是默认模式，适合系统设置、Shelter 工作资料、日志、权限、UIAutomator2 和可验证的批量操作。它不需要 Skydive。
- **实时模式**仅用于连续点击、滑动、持续画面反馈或视觉模型参与的任务。它使用已初始化的 SkyPhone 直接 MCP。`with p.realtime(idle_secs=5) as live` 提供 `screenshot`、`tap`、`swipe`、`tap_text`、`launch_app` 和 `nav`，并复用短暂的 scrcpy 控制连接。它不自动登录、不启动 Skydive，也不代替本地模式的用户空间检查。
- 只有用户明确同意屏幕上传和实时任务时，才调用 `realtime.start_skydive(p, instruction, seconds, approved=True)`。这会访问 Skydive，受账号权限和额度限制。初始化不会导入登录凭据。

### 真机测速基准

在 Android 16 nubia NX769J 真机、USB 连接和完整初始化环境下，用相同任务“打开系统设置、截图、返回桌面”各测试 3 轮。Phone 本地模式中位总耗时为 **719.5 ms**，SkyPhone 实时模式为 **2834.8 ms**。本地模式约快 3.9 倍。该结果是当前设备和任务的参考值，不代表所有任务和设备，但确立默认策略：确定性、批量、单次操作优先本地模式，连续视觉交互才启用 SkyPhone。

不要同时用 UIAutomator2 和实时模式读取控件。实时模式结束后再使用 `p.ui`。失败的动作不会自动重放，先重新观察设备。

## 设备授权

仅在用户为当前任务通过技能选择器显式选择 Phone 后连接设备。普通文字提及、初始化请求、历史记录和示例不授权设备操作。未提供设备任务时先询问。一次授权只覆盖当前任务。只执行任务需要的动作，不注册全局 MCP。

## 会话

从本文件所在目录解析 scripts/session.py，使用安装了 requirements.txt 依赖的 Python 3.10+。优先使用已配置的虚拟环境。若存在 PHONE_RUNTIME 或默认的 CODEX_HOME/phone-mcp-runtime（CODEX_HOME 默认为 ~/.codex），可使用其中的 env/Scripts/python.exe 或 env/bin/python。

    python -X utf8 scripts/session.py --check
    python -X utf8 -i scripts/session.py

第一条只检查本机依赖，不连接手机。Mobile MCP 和 scrcpy 均可缺省，按需使用 ADB 点击、简单输入和系统录屏。若已安装的可选工具不兼容，启动前可设置 PHONE_MCP_SERVER=off 或 PHONE_SCRCPY=off。动作报错时先检查结果，避免重复发送。第二条在交互终端中创建 p，保留同一个会话直到任务完成，用 exit() 退出。初始化报错时退出排查，不沿用旧会话。支持在任务目录编写脚本，将本技能的 scripts 加入 Python 模块路径后使用 from phone import Phone 和 p = Phone()。

默认选择唯一在线 USB 真机。多设备时先核实目标，传 --serial 或 Phone(serial=...)，无法确认 USB 时请只保留目标设备。不要自动切换到无线设备或模拟器。对多用户和工作资料，先看 p.users()，用 p.focus() 的 user、package、activity 确认目标。相同包名可能存在于多个空间，不要硬编码用户编号。跨资料命令被拒时通过授权的前台界面操作。

任务只涉及已知应用时，用 `--allow 包名`（可重复）或 `Phone(allow=["包名"])` 限定本次会话。之后 `p.type_ascii`、预览点击和 `p.mcp` 会先核对前台应用，不在名单内就报错，实时模式和 Skydive 会被拒绝。该限制用于防止误操作，不覆盖 `p.adb` 和 `p.ui` 的直接调用，也不是安全隔离。

## 观察与操作

1. 先检查前台窗口。将预期包名、已核实的数字用户 ID 和目标文本代入下例。截图仅限任务范围，路径放在任务临时目录，每次使用新文件名。遇到锁屏、身份认证、意外切换应用或不明确的敏感操作时停下核对。

       s = p.screen(package, user=uid)
       result = s.inspect("work/view01.png", target=label)
       print(result)

2. inspect 返回本包控件列表，可省略 target 或精确匹配文字、描述、完整资源 ID。操作前 s.check()，优先用 p.ui 的唯一选择器。控件树由 UIAutomator2 读取，不要并发运行 uiautomator dump。服务冲突时先核对归属，不中止他人的进程。
3. 找不到控件时返回 Preview。用 frame = result 或主动调用 frame = s.preview("work/view02.png", width=400)。查看 frame.path 后按预览像素调用 frame.tap(x,y)，frame.point(x,y) 只换算坐标。预览限一次点击、60 秒内有效，会检查窗口、尺寸和画面变化。检查无法消除所有竞态。滚动和切页后重新观察，勿盲点或重复提交。原图用 p.shot(path)。
4. 输入前确认焦点。仅需简单英文和数字时可用 p.type_ascii("test-42")，不会自动提交。不要通过命令行输入密码或令牌。可选的 Mobile MCP 支持 p.mcp("type_keys", text="AI", submit=False)，保持 MOBILEMCP_LEGACY_ROBOT=1。勿通过桌面投屏、宿主剪贴板或更换输入法代替设备操作。
5. p.wait_for(probe, accept, timeout=8) 轮询只读函数并返回满足条件的值，例如 p.wait_for(p.focus, lambda f: (f.user, f.package) == (uid, package))。省略判断函数时等待真值。单次探测耗时另计。异常直接抛出，超时重新观察，不重放动作。只核验任务相关的实际效果。

p.adb("shell", ...) 可用于诊断、限定包的日志和已授权的安装。p.record("work/clip.mp4", 10) 优先用 scrcpy 无窗口静音录屏。未找到时尝试 Android 自带的 screenrecord，仅支持 1–180 整秒的 MP4。会在设备 /data/local/tmp 短暂保存文件，断连后核实清理。检查视频和帧时间，勿据此判断音画同步。操作占用手机前台。结束后恢复临时导航，保留用户要求的变化，清理临时敏感截图，报告实测结果和未验证项。
