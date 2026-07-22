# 外部学习者试用：Week 1 Attention

## 适合谁

你会一点 Python，愿意编辑文件并在终端粘贴命令。你不需要预先学过矩阵、
softmax、Q/K/V 或 attention；这些属于课程本身。

## 从零开始

1. 在一个全新目录 clone 本仓库，并进入仓库根目录。
2. 运行：

~~~bash
uv sync --group dev
~~~

3. 复制 .env.example 为 .env，只在本地填写自己的 SILICONFLOW_API_KEY。
4. 运行：

~~~bash
uv run learning-os doctor
~~~

修复所有 [阻塞] 或 [需操作] 项。

5. 开始学习：

~~~bash
uv run learning-os agent week-01
~~~

## 保存一次学习证据

Agent 会指定当前 Gate 的答案文件。完成后只需执行：

~~~bash
git add homework_answer/week-01/gate-xx.md
git commit -m "answer: week 01 gate xx"
~~~

回到 Agent 输入 /submit。Agent 不会替你写答案、commit 或 push。

## 隐私与成本

.env、.learning-os/ 和 .grader/ 都留在本机，且不要提交。/submit 只会发送当前
已提交 Gate 的回答、课程允许的图片附件和判定所需 rubric 给 SiliconFlow；它
不会发送 API Key、整个仓库、其他作答或本地学习记录。

Provider 可能收费。请使用自己的账户，并在试用前确认可用额度。

## 遇到问题时

先重新运行：

~~~bash
uv run learning-os doctor
~~~

反馈问题时可以附上该检查输出与命令错误文本；不要附上 .env、API Key 或整个
.learning-os/ 目录。
