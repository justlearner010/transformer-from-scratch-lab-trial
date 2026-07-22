# 外部试用仓库：来源快照交接

本文件仅供维护者使用。开发仓库是唯一实现真相；外部试用仓库只接收已经通过
验证的快照，不承载 Runtime 核心开发。

## 生成前检查

在开发仓库根目录运行：

~~~bash
git status --short
uv run pytest -q -m 'not live'
git rev-parse HEAD
~~~

只有 git status --short 没有输出且测试通过时，才记录该 HEAD 为试用来源。

## 不得复制

不得复制 .env、.learning-os/、.grader/、.venv/、.pytest_cache/、tmp/、
*.egg-info/、未提交作答或任何 Provider 输出。不得从作者电脑复制 API Key。

## 试用仓库必须包含

- pyproject.toml、uv.lock、.gitignore 与 .env.example；
- README.md、EXTERNAL_TRIAL.md 与 学习入口.md；
- weeks/、resources/、tasks/、labs/ 与 course-manifests/；
- learning_runtime/、课程模板以及用于复验的 tests/。

## 发布后的复验

在一个全新目录 clone 试用仓库，按 EXTERNAL_TRIAL.md 完成安装、doctor、Agent
启动、Gate 0、Git 证据保存和一次真实 /submit。

任何需要作者 alias、内部路径或手工复制文件的步骤，都是开发仓库需要修复的
产品缺陷，不能写进试用说明。

本手册不指定远端名称，不创建远端、不推送分支，也不调用 Provider。上述操作
都应在外部验收通过后获得单独授权。
