# WPS 报告制作与回读

沿用 [guest.md](guest.md) 的 $py、$s。先验证 Python 能导入 docx、PIL、pypdf，宿主有 Windows PowerShell 5.1、KWPS.Application 和 pdftoppm。缺库时在工作用虚拟环境准备 python-docx、Pillow 和 pypdf。没有 WPS 时可以单独做 DOCX 插图，另选可验证的转换器；禁止只改扩展名。

## 模板与图文

限定可信模板，另建工作目录。wps.ps1 仅在新的输出目录中处理一份副本，使用隔离的 WPS 实例，禁止自动运行宏。OutDir 必须是新目录。以下示例分别生成 report.docx、最终 report.doc 及回读后的 review.pdf、review.txt。源为 DOCX 时可直接用 report.py。只核验成品可传 -Format pdf。

~~~powershell
$wps = Join-Path $s 'wps.ps1'
powershell.exe -NoProfile -STA -File $wps -Source $template -OutDir "$work\input" -Format docx
if ($LASTEXITCODE) { throw 'Template conversion failed' }
Get-Content "$work\input\review.txt" -Encoding UTF8
~~~

建立 UTF-8 的 plan.json，archive 相对于计划文件目录，可用绝对路径。每一项 anchor 必须与原模板中一个完整段落去掉首尾空白后完全相同，支持表格内段落。优先选择具体步骤或唯一题干。不要盲目替换重复的“在下方作答”。同一锚点下的多条内容依次列入 blocks。图片只能用章目录中的原始文件名，依据 index.jsonl 验证；老目录无索引时先核实来源，在 block 提供 sha256。宽高为厘米上限，保持原图比例，按模板栏宽设定。

~~~json
{
  "archive":"04 实验截图/实验08",
  "width_cm":14,
  "height_cm":12,
  "fields":[
    {"table":1,"row":5,"label_col":3,"label":"实验时间","before":"年  月  日  时  分","value":"根据真实记录填写"}
  ],
  "sections":[
    {"anchor":"Section 1 - Update the ProcessListItems Servlet",
     "blocks":[{"text":"读者 2 登录后，列表显示三条借阅记录。","file":"实验08_01_借阅列表.png","caption":"读者 2 的借阅列表"}]}
  ]
}
~~~

fields 可省略。行列从 1 开始，横向合并单元格只算一次。仅在标签及右邻的原文同时匹配时修改右邻格。日期从操作记录核实，未知不填。封面独立段落、复杂表格或带域的正文根据模板另行处理。整个计划只是结构示例，不可直接当作结果。不要删模板中的题目、未答项或规定格式。

~~~powershell
& $py "$s\report.py" "$work\input\report.docx" "$work\plan.json" "$work\filled.docx"
if ($LASTEXITCODE) { throw 'Check anchor, field or image' }
powershell.exe -NoProfile -STA -File $wps -Source "$work\filled.docx" -OutDir "$work\final" -Format doc
if ($LASTEXITCODE) { throw 'Final conversion failed' }
& $py "$s\audit.py" "$work\final\review.pdf" "$work\pages" --compare "$work\input\review.pdf" --archive $shots --figures $figureCount --require $studentId
~~~

audit.py 的输出目录必须未创建。--compare 可多次提供，支持模板和经授权的参考 PDF。默认只查 Section n - 编号顺序，中文标题可以传 --pattern 正则并用捕获组提取编号。--require、--exclude 按需重复。--figures 对应整份文档从 1 连续编号的图注总数，沿用旧图号时改做逐项核对。检查失败要区分提取异常和真实缺失。

用图片查看工具检查 sheet-*.jpg，再读对应 p-*.png。关注时间标签错位、封面信息、空白、跨页、图注与图分离、窗口是否可读。保留题目不代表已有答案，逐节对齐“要求 → 本人操作 → 实测结果 → 图号/日志”，区别必做、选做和未验证。模板含大量预留空行时，在副本中只收紧已答区域多余的空段，保留分节符、图形、边框和未答项。对比同学只查漏，不追求一样的页数。

## 进度与归档

若本课程已有统一进度文件，优先沿用并记下新的成品路径。另有 checkpoint.py 可把 UTF-8 JSON 的状态和证据哈希追加到课程下 00 自动化进度.md，不写账号口令。evidence 使用课程内的相对路径。

~~~json
{"state":"待复核","environment":"已确认的 VM 和工程","verified":"写实际结果","open_issues":"待核对第 2 页","next":"查看回读 PDF","evidence":["04 实验截图/实验08/实验08_01_借阅列表.png"],"reviewed":false}
~~~

~~~powershell
& $py "$s\checkpoint.py" $course 8 "$work\progress.json"
# 确认实物并复核后，在新状态中设置 reviewed 为 true，清空 open_issues
& $py "$s\checkpoint.py" $course 8 "$work\reviewed.json" --release "$work\final\report.doc" --dest $finalPath
~~~

归档会核对格式标识与源/目标哈希，同名不同内容拒绝覆盖。WPS 未保存的更改不在磁盘副本中，先确认已保存。根据当次课程规定使用完整文件名。不要夹带测试副本、进度、用户名口令、临时日志和参考作业。
