# 秒杀 VMware 虚拟机实验作业的 Codex Skill

给 **Windows + VMware Workstation** 实验环境用的 Codex Skill。它把运行来宾程序、采集截图、填写 Word 模板和核验报告拆成可单独执行的步骤。可以让助手操作一台已授权的实验机，也可以自己动手，只把截图归档和报告整理交给助手。

*A Codex skill for Windows-based VMware Workstation labs. Run reviewed guest tasks, archive original screenshots, and check template-based reports. The Python tools can also run independently.*

[安装](#安装) · [适用范围](#适用范围) · [操作与排错](references/guest.md) · [图文报告](references/report.md) · [IBM 实验经验](references/ibm.md) · [MIT](LICENSE)

## 适用范围

| 你想做的事 | 可以用到的功能 | 前提和边界 |
|---|---|---|
| 接续 DB2、Java Web、WebSphere 或类似实验 | 查看运行中的 VM，用 `vmrun` 传文件、执行批处理、取回日志和截图 | 自备实验机、软件、账号与课程材料。来宾批处理按 Windows 编写，需逐项审阅实验命令 |
| 自己操作、助手整理 | 接收 PNG、JPEG、BMP，按章编号、原样复制、记录 SHA-256 | 单独归档图片不需要 VMware、WPS 或来宾密码 |
| 验证 Web 实验 | 按顺序检查 HTTP 状态码、正文、出现次数和 Cookie 会话 | 仅限授权的同源测试地址。登录字段和断言要按实际应用配置，跳转不自动跟随 |
| 在课程模板里填写报告 | 在唯一段落或表格单元格中填入简短说明、插图及图注，校验标签和图片来源 | 直接编辑 DOCX。旧版 DOC 需通过 WPS 转换并回读。复杂域、重复锚点和特殊版式需人工适配 |
| 检查与交接 | 对照 PDF 小节顺序、查图号、生成逐页预览、写入进度和成品哈希 | 自动检查无法判断答案是否正确、图片是否真正证明了某项结果，仍需逐节核验 |

**完整流程的目标环境** 是 Windows 宿主机、VMware Workstation、本机可调用的 `vmrun` 和运行中且安装了 VMware Tools 的 Windows 来宾。图形操作还需要已登录、可见且焦点正确的交互桌面。脚本默认使用 `C:\Windows`，旧版 Java 辅助工具需按来宾 JDK 编译。

**没有验证的组合** 包括 macOS 或 Linux 宿主机、Linux 来宾批处理、VMware Fusion、ESXi、VirtualBox、Hyper-V 和无桌面的服务器。独立的图片或 DOCX 工具可以单独测试。仓库没有为这些虚拟化平台提供控制适配器。

**需要使用者另行准备** 的内容包括虚拟机镜像、实验软件及其授权、题目、报告模板和具体业务代码。仓库不提供作业答案、虚构截图、通用教学网站登录器或自动交卷程序。网页暂存需要另有可用的浏览器工具并得到明确授权。仅在课程或组织允许的范围内使用。

## 安装

在 PowerShell 中运行。示例使用 Git 和已安装的 Python 3.10+，推荐 Python 3.12。若目标已存在，先核对本地改动，不要覆盖。

~~~powershell
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME\.codex" }
$skill = Join-Path $root 'skills\vmware-lab'
if (Test-Path -LiteralPath $skill) { throw "目录已存在，请先检查 $skill" }
git clone https://github.com/Tibefox/vmware-lab.git $skill
if ($LASTEXITCODE) { throw "克隆失败" }
Set-Location -LiteralPath $skill
python -m venv .venv
$py = Join-Path $skill '.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
~~~

重新打开 Codex 会话，用 `$vmware-lab` 调用。只用命令行时，也可克隆到普通目录，在仓库根目录执行以下示例。请把真实资料、测试输出和报告放在仓库外。

| 按需安装 | 用途 |
|---|---|
| VMware Workstation 及 VMware Tools | `list`、`status` 和需要来宾登录的操作。若自动查找失败，将 `VMRUN` 指向可信的 `vmrun.exe` 绝对路径 |
| Windows PowerShell 5.1、支持 `KWPS.Application` 的 WPS 文字 | DOC 与 DOCX 互转，导出 PDF，回读另存结果 |
| Poppler 的 `pdftoppm`，加入 PATH | 生成 PDF 分页预览、完整文档自检 |
| 来宾 JDK | 仅在需要用 Java Robot 操作可见窗口时安装 |

Python 包通过 [requirements.txt](requirements.txt) 安装。仓库不附带 VMware、WPS、JDK 或 Poppler。

## 三种用法

**先看状态，不修改来宾。** 从列表中确认完整路径，尤其要区分原机和克隆机。

~~~powershell
& $py .\scripts\vm_lab.py list
$vmx = Read-Host '输入已确认的 .vmx 完整路径'
& $py .\scripts\vm_lab.py --vmx $vmx status
~~~

**只整理手工截图。** 选用自己的原图。脚本不改写源文件，同名冲突会停止。

~~~powershell
$course = Join-Path $HOME 'Documents\LabDemo'
$image = Read-Host '输入截图文件完整路径'
& $py .\scripts\vm_lab.py archive $course 2 1 '建库结果' $image
~~~

生成 `04 实验截图/实验02/实验02_01_建库结果.png` 和同目录的 `index.jsonl`。扩展名依原图格式而定。重测可用步骤号 `01a`。哈希用于发现归档后的变化，无法证明截图内容的真实性。

**让助手完成一章。** 给出允许使用的课程目录、目标来宾和操作范围。例如：

> 使用 $vmware-lab。只做第二章，先核对当前虚拟机和模板，保留已有数据库。按实验要求做测试，截取完整窗口，填写报告副本并导出 PDF 检查。遇到账户或数据覆盖问题停下来告诉我。先不上传。

如果需要自己操作，可改为“只指导我操作，我发截图后你归档并填写报告”。不同模型和客户端能使用的命令、读图能力与插件不同。先试一个可逆步骤，再扩展到整章。

## 自检与验证范围

~~~powershell
# 使用临时文件与本地回环服务，不需要真实虚拟机或课程资料
& $py -m unittest discover -s tests -v

# 需要 WPS 和 pdftoppm，无须登录来宾
& $py .\scripts\probe.py
~~~

第二条命令会生成一页合成测试材料，完成归档、插图、DOC 转换及 PDF 回读。打开输出的 `p-1.png`，读取 `READ` 后的六个字符，然后运行 `& $py .\scripts\probe.py --answer $probeDir $visibleCode`。将两个变量设为输出的临时目录和识别码。测试页仅供自检。

公开版发布前在 Windows 上验证了虚拟机枚举与 Tools 状态、WPS 文档往返、PDF 渲染及测试页读图。离线测试覆盖截图防覆盖、图片改动检测、合并单元格、缺失锚点、模拟来宾失败和本地 HTTP 断言。Java 辅助工具只做了编译与帮助检查。公开版未在其他机器上验证真实来宾登录、GUI 操作或整门课程的无人值守运行。

## 使用边界与隐私

- 只操作获准使用的实验机。先检查快照或备份。执行批处理、数据库写入或 POST 之前，核对命令、目标和可回退范围。超时后先查副作用，避免重复执行。
- 来宾凭证优先通过本机交互提示提供。`vmrun` 会在子进程参数中接收凭证，本机有相应权限的进程可能看到。不要在对话、计划文件、代码或日志中记录密码。仅使用可信模板和经过审阅的用例，`env_form` 会向目标发送指定的环境变量值。
- 切换在线模型前确认是否允许向其发送文件、截图或日志。分享问题时只附脱敏的最小复现，先检查窗口标题、用户名、学号、目录和访问令牌。
- `checkpoint.py` 只在本地归档并记录状态。网页上传、暂存和最终提交是独立操作。不要把任何一次授权扩展到后续操作。

## 项目结构

[SKILL.md](SKILL.md) 是助手入口。[scripts/](scripts/) 包含八个工具，按需调用。[references/](references/) 提供来宾控制、实验故障分析及报告配置示例。[tests/](tests/) 提供离线验证。

## 许可

本项目代码和文档采用 [MIT License](LICENSE)。第三方软件、课程资料和商标各自归其权利人所有。本项目为独立工具，与 VMware、IBM、WPS 或 OpenAI 无官方隶属关系。
