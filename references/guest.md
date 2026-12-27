# VMware Workstation 操作

以下是宿主 PowerShell 示例。用当前技能的实际目录和本次任务目录。先核对用户指定机器，禁止选第一台碰运气。

~~~powershell
$skillsRoot = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME 'skills' } else { "$env:USERPROFILE\.codex\skills" }
$s = Join-Path $skillsRoot 'vmware-lab\scripts'
$py = Join-Path $s "..\.venv\Scripts\python.exe"
$vm = Join-Path $s 'vm_lab.py'
& $py $vm list
# 将 $vmx 设为上一步确认的完整 .vmx 路径
& $py $vm --vmx $vmx status
~~~

如未使用仓库内的虚拟环境，请把 $py 设为安装了依赖的 Python 路径。vmrun 按 VMRUN 指定的绝对路径、VMware 注册表、PATH查找。状态检查不需要密码，不启动或恢复机器。Tools 不是 running 时先检查电源、当前快照、工具服务及用户会话。离开电脑前需要无人值守时按授权检查唤醒条件和恢复方案。

## 来宾操作

使用已授权的实验账号。新建的实验目录和输出放在仓库之外。脚本优先读取进程临时注入的 VM_LAB_PASSWORD，否则在交互终端本地安全提示输入。不要将密码写入命令文本、配置、报告或进度。vmrun 本身需向子进程传递凭证，命令行可能被本机进程查看。无安全输入通道时改用用户本机运行，或先做离线工作。不要把真实凭证发给模型。

~~~powershell
$guest = @('--vmx',$vmx,'--user',$guestUser,'--timeout','120')
& $py $vm @guest login-check
if ($LASTEXITCODE) { throw 'Check account before continuing' }
& $py $vm @guest capture $course 8 1 '借阅列表'
# 用户手工发来的图只需归档，无需打开虚拟机
& $py $vm archive $course 8 2 '未借书的读者' $imagePath
~~~

capture 使用 VMware 原始画面。archive 原样复制并核对 SHA256，生成 04 实验截图/实验08/index.jsonl。同名拒绝覆盖，重测用 02a 等新编号。先查看完整图片，确认无登录屏、密码或无关个人内容。需要脱敏时优先重新摆放窗口后复截。不要将工具运行日志当作要求的应用界面。

~~~powershell
& $py $vm @guest batch $jobCmd $work --include $payload
if ($LASTEXITCODE) { throw 'Check stage and run.log' }
& $py $vm @guest pull $newLocalPath $guestFile
& $py $vm @guest push $localFile $newGuestFile
& $py $vm @guest launch 'C:\Windows\system32\notepad.exe' $guestFile
~~~

- batch 只运行审阅过的 Windows 来宾 .cmd，默认 Windows 目录为 C:\Windows。用 ASCII 或来宾代码页、CRLF，避免 XP 的 UTF-8 BOM 问题。脚本在独立的 lab_随机编号 目录内运行，输入文件用文件名引用。可用 --guest-root 选择有写权限、无空格的临时目录。先用只含 ver 和 exit /b 0 的探针测试。可选 --include 重复传入依赖。检查打印的本地目录中的 run.log、rc.txt 与业务结果。超时按单个 vmrun 调用计，来宾可能仍在运行。保留目录供查错。
- push 只传到确认不存在的目标，存在性返回不明确时停止。pull 指定本地新文件及绝对来宾源路径。业务文件先备份、核对，避免覆盖原项目。
- launch 仅表示已发起。旧式 IDE 看不到控件时，可在临时工作目录用来宾自己的 JDK 编译 LabInput.java，先确定当前前台，随后以 launch 运行来宾 java.exe，参数依次为 -cp、来宾类目录、LabInput 和动作。m:300,140 移动，left 或 right 点击，k:17,83 为 Ctrl+S，w:250 等待。动作只针对已确认状态，窗口改变后先重新截图。不要用宿主新版 javac 生成老 JVM 无法加载的 class。宿主可运行 java -cp <目录> LabInput --help 测试帮助，不产生输入。
- 如果没有交互式登录，命令可能成功而画面仍为锁屏。多用户来宾还要确认实际可见的桌面属于哪个账号。无法用 VMware Tools 时，保留原操作边界，选择现有的共享目录、已授权远程终端或用户逐步截图方式。

## 应用验证

http_check.py 用本机直接访问授权实验地址。以 JSON 数组指定测试，用同一 Cookie 会话顺序执行，fresh 重建会话，拒绝跨源地址和自动跳转。应检查业务内容，登录页或错误页也可能返回 200。

~~~json
[
  {"label":"初次访问","path":"Login","contains":["Login"],"fresh":true},
  {"label":"登录后的书目","path":"ProcessLogin","form":{"PATRON_ID":"2"},"env_form":{"PASSWORD":"LAB_TEST_PASSWORD"},"contains":["Book"],"absent":["Exception"]}
]
~~~

~~~powershell
& $py "$s\http_check.py" $baseUrl $caseFile --post
~~~

URL、字段和断言以实测为准。只执行手工检查过的用例文件，env_form 会把指定的环境变量发往目标服务。每项可设置 status、encoding 和 counts，例如 {"<tr>":4}。POST 需显式 --post，失败即停。不打印响应正文或密码。重定向需单独验证目标。预期 500 时还应验证错误正文，解除故障后重测成功。

## 换模型或换电脑时的离线自检

在已授权本地环境运行以下脚本。它在系统临时目录制作带有随机识别码的测试页，把渲染图插入临时文档，转存为 DOC，重新导出 PDF 检查。--vmx 可省略，提供时只读检查 VMware Tools。测试材料仅供校验，不得进入实验报告。

~~~powershell
& $py "$s\probe.py" --vmx $vmx
# 用当前客户端的图片查看工具打开输出的 p-*.png，从渲染图读出 READ 后六位
& $py "$s\probe.py" --answer $probeDir $visibleCode
~~~

按画面作答，不从中间文件推算。若模型没有读图工具，明确标记视觉环节待人工核验。成功只验证本机工具和本次简单识图。换模型后还要用授权来宾账户试跑一个真实、可逆的小步骤，再决定后续范围。非默认供应商是否能接收文件和截图取决于客户端及用户授权，优先用无真实资料的测试页。
