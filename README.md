# 📅 HolidayCountdown

### 一个支持智能假期解析、自动 ICS 缓存、本地下班倒计时的桌面工具（PyQt6）
![浅色界面](预览.png)
![暗色界面](预览-暗色.png)

轻量级桌面工具，能够自动获取中国节假日 ICS 数据，并展示：

* 各假期的总天数  
* 排除调休后的实际放假天数  
* 排除调休与周末后的真实休息天数  
* 中午与晚上两段下班倒计时  
* 可选置顶、锁定窗口、透明度调节  
* 本地 ICS 缓存，离线仍可正常使用  

项目使用 **PyQt6** 开发，支持 Windows 10、11（其它平台理论可运行但未测试）。

---

## 🙏 数据来源（Credit）

本项目使用中国法定节假日 ICS 数据，来源：

**📌 https://github.com/lanceliao/china-holiday-calender**

感谢该项目长期维护官方节假日数据。

---

## ✨ 功能特点

### ✅ 假期展示功能
* 自动从远程下载最新 ICS 文件  
* 离线自动读取本地缓存  
* 按时间顺序显示假期  
* 每条假期展示：
  - 假期名称  
  - 日期范围  
  - **总天数**  
  - **排除调休后的天数**  
  - **排除调休与周末后的真实休息天数**

### 🧠 智能 ICS 解析
* 自动识别调休补班  
* 同步失败时保留已加载的日历，不覆盖有效缓存

### ⏰ 双段下班倒计时
| 下班时间 | 倒计时 |
|---------|--------|
| 中午（默认 12:00） | 中午下班倒计时 |
| 晚上（默认 18:00） | 晚上下班倒计时 |

可自定义并自动保存。

### 🪟 实用桌面功能
* 置顶  
* 锁定时仅允许解除锁定，倒计时和日历同步继续运行
* 透明度滑条  

### 📦 配置自动保存
Windows 配置保存在 `%LOCALAPPDATA%\HolidayCountdown\config.json`，首次启动时尝试读取旧配置。

* ICS 网址  
* 中午 / 晚上下班时间  
* 自动刷新间隔  
* 窗口位置、置顶、锁定、外观及托盘偏好

### 💾 本地 ICS 缓存
* 首次联网成功后落地到 `holiday_data.ics`  
* 下次启动自动读取  
* 无网仍可正常使用  

---

## 📥 安装方法

### ✔ 方法一：运行源码

建议使用 Python 3.11 或更高版本。

```bash
pip install -r requirements.txt
python main.py
```

### ✔ 方法二：使用 Release 的 EXE 安装包

在 GitHub Release 页面下载即可运行。

---

## Windows 桌面操作

- **置顶**让窗口保持在普通窗口上方，可独立于锁定切换。
- **锁定**会在标题栏中仅保留解锁操作，并冻结位置和大小。锁定时无法最小化、关闭、退出或更改设置。点击右上角或托盘菜单中的「解除锁定」即可恢复。锁定用于防止误操作，无法阻止系统关机或任务管理器终止进程。
- **标题栏**可拖动和双击最大化或还原，滑块实时调整透明度。点击下班卡片里的午间或晚间时间即可修改，按回车或移开焦点确认，修改自动保存。
- **设置**可切换跟随系统、浅色、深色，调整同步间隔及启动行为。
- **托盘**单击显示或隐藏，双击显示，右键打开菜单。图标颜色跟随任务栏主题。关闭窗口默认隐藏到托盘，可以在设置中关闭此行为。
- **开机自启**默认关闭。开启后通过当前用户的 Windows Run 启动项在登录时启动，可选隐藏到托盘。若上次已锁定，启动时优先显示窗口以便解锁。手动重复启动会唤回已有窗口。
- **离线日历**先读用户缓存，再尝试内置数据。默认日历源优先直连，连接失败时使用系统网络设置重试一次。自定义地址始终沿用系统网络设置。后台联网更新成功后会把缓存写入 `%LOCALAPPDATA%\HolidayCountdown\holiday_data.ics`。

## 测试和打包

在项目根目录用 PowerShell 执行。打包需要 PyInstaller 6 和 Inno Setup 6.7，确保 ISCC.exe 已加入 PATH。

```powershell
python -m unittest discover -s tests -v
python -m pip install "pyinstaller>=6,<7"
python -m PyInstaller -w --noconfirm --clean --onedir --name HolidayCountdown --icon=icon.ico --add-data "icon.ico;." --add-data "holiday_data.ics;." --collect-data ics --collect-data tatsu main.py
ISCC.exe default.iss
```

可直接运行 `dist\HolidayCountdown\HolidayCountdown.exe`，分发时需保留整个目录。安装包输出到 `setup\HolidayCountdown-1.4.4-Setup.exe`。

---

## 📜 License

本项目采用 **CC BY-NC 4.0** 协议发布。
