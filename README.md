# 今日待办

一款面向 Windows 10/11 的本地桌面待办小组件。它以无边框悬浮窗常驻桌面，采用支持浅色 / 深色切换的液态玻璃主题，并提供今日任务、完成进度、历史记录、跨天延续、系统托盘和开机启动。数据仅保存在当前电脑，不需要账号或网络。

## 使用方式

- 在输入框中填写待办，按 `Enter` 或点击 `+` 保存。
- 点击标题栏的月亮 / 太阳按钮切换深色或浅色主题，选择会自动保存。
- 勾选任务即可完成；双击任务文字可以编辑。
- 较长的任务会自动折叠并显示“详情”，点击可展开完整内容或再次收起。
- 鼠标移入任务卡片后可以删除，删除后 5 秒内可撤销。
- 使用日期两侧的箭头查看历史记录；历史日期为只读。
- 昨日未完成任务会在下一次打开时延续到今天，原日期显示为“已延续”。
- 标题栏菱形按钮控制窗口置顶；关闭按钮只隐藏到系统托盘，需从托盘菜单选择“退出”才能结束程序。

用户数据位于：

```text
%LOCALAPPDATA%\TodayTodo\data.db
```

卸载程序默认保留该数据库，重新安装后仍可继续使用。

## 从源码运行

需要 Windows 10/11 x64 和 Python 3.12。打开 PowerShell，在项目目录执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m today_todo
```

运行测试：

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q
```

## 构建 Windows 安装程序

除 Python 3.12 外，需要安装 [Inno Setup 6](https://jrsoftware.org/isinfo.php)。随后执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
```

构建产物：

```text
dist\TodayTodo\                         可直接运行的应用目录
dist\installer\TodayTodo-Setup-1.0.0-x64.exe
```

只生成应用目录、不生成安装器：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 -SkipInstaller
```

安装程序默认按当前用户安装，不要求管理员权限；桌面快捷方式和开机启动均为可选且默认不勾选。

## 项目结构

```text
src/today_todo/       应用、界面和 SQLite 数据层
tests/                数据与无头界面测试
packaging/            PyInstaller 和 Inno Setup 配置
scripts/              图标、预览和构建工具
```
