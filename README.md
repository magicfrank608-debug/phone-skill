# Phone Skill

A Codex skill for USB-connected Android devices. Inspect the foreground app, distinguish Android profiles and verify UI changes in one Python session. Device access requires explicit skill selection.

Phone 让 Codex 通过 USB 操作 Android 真机。同一个应用装在多个空间时，可以按用户和包名核对前台窗口。读不到控件时，Phone 提供带坐标映射的预览图，由操作者确认点击位置。

## 安装

下载 [v1.0.0 的 phone-v1.0.0.zip](https://github.com/ya-hu666/phone-skill/releases/tag/v1.0.0)，将其中的 phone 文件夹放入 Codex 技能目录（默认 ~/.codex/skills）。已有同名技能时先备份。也可从仓库直接复制 phone/。

准备 Python 3.10+ 和 Android SDK Platform-Tools。将 adb 加入 PATH，或用 PHONE_ADB 指定可执行文件的完整路径。在已安装的 phone 目录中执行以下命令，使用同一个 Python 环境。

~~~sh
python -m pip install -r requirements.txt
python scripts/session.py --check
~~~

推荐用独立虚拟环境。默认可将它建在 ~/.codex/phone-mcp-runtime/env，Windows 用 env/Scripts/python.exe，macOS 和 Linux 用 env/bin/python。检查命令只查找依赖，不启动 ADB 或连接手机。

## 使用

在手机上启用 USB 调试，仅授权可信电脑。在 Codex 技能选择器里显式选择 Phone，并说明本次任务。例如：

> 确认当前应用属于哪个用户空间。只读检查，不切换应用。

手动调试时，在 phone 目录执行以下命令。连接多台设备时加 --serial 和目标序列号。如果 ADB 无法确认 USB 传输，请只保留目标设备。

~~~sh
python -X utf8 -i scripts/session.py
~~~

~~~python
print(p.users())
print(p.focus())
~~~

一次会话只处理一项任务。用 exit() 退出。更多操作示例见 [SKILL.md](phone/SKILL.md)。

## 可选功能

| 功能 | 依赖与配置 |
| --- | --- |
| 读取控件与自动化 | UIAutomator2 和 Pillow 已列入 requirements.txt。首次使用 UIAutomator2 时可能在手机上部署辅助服务。 |
| Mobile MCP | Node.js 20+。在运行时目录执行 npm install @mobilenext/mobile-mcp@1.0.22，或将 PHONE_MCP_SERVER 指向本地 JS 入口。可用 PHONE_NODE 指定 Node。 |
| 静音录屏 | 安装支持 --no-window 和 --time-limit 的 scrcpy，加入 PATH 或设置 PHONE_SCRCPY。 |

PHONE_RUNTIME 可覆盖运行时目录，默认位于 CODEX_HOME 下的 phone-mcp-runtime。未设置 CODEX_HOME 时使用 ~/.codex。运行时目录的 adb.path 可保存本地 ADB 路径，优先级低于 PHONE_ADB。也支持 ANDROID_HOME 和 ANDROID_SDK_ROOT。

没有安装 Mobile MCP 时，预览点击直接用 ADB。已发送的操作出错时不会自动重试。预览检查只覆盖前台窗口、屏幕尺寸、时间和画面差异，无法保证识别所有弹窗。手机操作会占用前台，截图可能包含私人内容。请勿提交截图、日志或本机配置。

## 测试范围

在仓库根目录执行以下命令。测试使用模拟设备、临时图片和虚拟窗口数据，不连接手机。

~~~sh
python -B -X utf8 tests/test_phone.py
~~~

v1.0.0 在 Windows 上通过了离线测试和本地依赖检查。其他桌面系统、不同 Android 厂商的窗口输出和真机操作仍需验证。受保护页面可能无法截图或读取控件。
