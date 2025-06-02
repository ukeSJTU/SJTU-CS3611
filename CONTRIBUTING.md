# 开发文档

关于`git`的操作，例如`git add`, `git commit`, `git push`等，请参考[git 官方文档](https://git-scm.com/docs)，我这里不讲解了。只有一点需要注意，提交信息请用英语，并且尽可能规范（请参考[conventional commits](https://www.conventionalcommits.org/en/v1.0.0/)）、内容应该描述这一次提交的改动，而不是"fix bug"、"add feature"等。

## 目录

-   [行为准则](#行为准则) (TODO: 添加行为准则)
-   [设置您的开发环境](#设置您的开发环境)
-   [运行 Pre-commit 钩子](#运行-pre-commit-钩子)
-   [运行测试](#运行测试)
-   [代码风格指南](#代码风格指南) (TODO: 添加代码风格指南)
-   [提交更改](#提交更改) (TODO: 添加提交指南)

## 设置您的开发环境

要开始开发，您需要设置一个虚拟环境并安装必要的依赖项。本项目使用 `uv` 进行包管理，并需要 Python 3.12。

1.  **安装 Python 3.12。**
    如果您尚未安装 Python 3.12，可以从 [python.org](https://www.python.org/downloads/) 下载，或使用像 `pyenv` 这样的版本管理器。正如 `.python-version` 文件所示，本项目配置为专门使用 Python 3.12。

2.  **安装 `uv`。**
    如果您还没有安装 `uv`，请按照 [官方 `uv` 文档](https://github.com/astral-sh/uv) 中的说明进行安装。

3.  **创建并激活虚拟环境。**
    导航到项目根目录并运行以下命令：

    ```bash
    uv venv
    source .venv/bin/activate  # Windows 用户请使用 `.venv\Scripts\activate`
    ```

4.  **安装项目依赖。**
    激活虚拟环境后，安装项目依赖项，包括开发依赖项：

    ```bash
    uv pip install -e ".[dev]"
    ```

    此命令以可编辑模式 (`-e`) 安装项目，并同时安装 `pyproject.toml` 文件中 `[project.optional-dependencies.dev]` 下列出的可选依赖项。

## 运行 Pre-commit 钩子

在确保设置好虚拟环境后，运行以下命令来安装 pre-commit 钩子：

```bash
pre-commit install
```

具体的 pre-commit 配置请看 [.pre-commit-config.yaml](.pre-commit-config.yaml) 文件。本项目使用 `ruff` 进行代码检查和格式化，并使用 `pyright` 进行类型检查作为 pre-commit 钩子。

你可以像下面这个样子手动运行 pre-commit 钩子：

```bash
pre-commit run --all-files
```

但是实际上每次执行`git commit`时，pre-commit 钩子会自动运行。如果你的某次提交失败了，请检查是不是有类型错误，或者代码风格错误。如果你的某次提交确实会无法通过`pre-commit`，请使用`git commit --no-verify`来跳过`pre-commit`。

---

## 运行测试

运行测试，默认参数请看 [pyproject.toml](pyproject.toml) 文件中的 `[tool.pytest.ini_options]`部分。

```bash
pytest
```

测试完成后会生成测试覆盖率报告，可以用浏览器打开 [htmlcov/index.html](./htmlcov/index.html) 文件查看测试覆盖率。

这个 pytest 不是自动运行的，我推荐你每次提交前运行一下，以免开发过程中意外破坏了原本正常的功能。目前的测试条件都非常松，你们基本上可以随便改，只要不破坏原本的功能就行。如果你发现 pytest 运行不通过，并且你确信和自己的改动无关，请在微信群里@我。

---

# 我要干什么？

## 测试开发

### 测试类型

测试主要分为三类，你只需要关注前两种：

-   单元测试：对单个函数、类、模块进行测试
-   集成测试：对多个模块、组件、功能进行测试（使用模拟的客户端和服务器）
-   系统测试：对整个系统进行测试（使用真实的客户端和服务器以及数据库连接）

开发前，你可以通过阅读：[test_config.py](tests/common/test_config.py) 和 [config.py](src/common/config.py) 文件了解测试的究竟是如何运行的。

你需要关注`pytest`里面的两个概念：

1. `markers`: 标记测试的类型，例如`@pytest.mark.unit`表示单元测试，`@pytest.mark.integration`表示集成测试，`@pytest.mark.slow`表示慢速测试。本项目可以使用的标记请看[pyproject.toml](pyproject.toml)文件中的`[tool.pytest.ini_options]`的`markers`部分。
2. `fixtures`: 这个是`pytest`提供的，用来在测试中模拟 TODO

### 压力测试

压力测试的文件全部集中在[scripts/stress](scripts/stress)目录下，你可以通过阅读[start.py](scripts/stress/start.py)文件了解压力测试的运行方式。

TODO

## Redis 服务端数据库缓存开发

首先简单了解一下什么是 Redis。然后自己在本地开发环境里面安装 Redis，并启动 Redis 服务。

所有的修改代码应该都在[src/server/database/storage.py](src/server/database/storage.py)文件中。最后在服务端[app.py](src/server/app.py)文件中初始化的时候`_initialize_storage`这个函数中实现判断逻辑：如果 Redis 可用，则使用 Redis 缓存，否则使用 SQLite 数据库。

你可以参考我昨天发给你的旧的版本的代码。

## Streamlit-客户端界面开发

首先需要熟悉一下 streamlit 这个框架以及开发逻辑。你可以自己先随便写几个页面感受一下。最重要的是理解 streamlit 里面 session_state 这个概念。

客户端的入口是 [main.py](src/client/ui/web/main.py)文件。比如说客户端上用户点击按钮来发送消息/执行操作，那么应该是关联到 [client.py](src/client/core/client.py)文件中的`send_message`函数或者其他的函数。

ClientCore 里面的方法会处理发送数据等问题，等到服务端返回消息的时候，会更新[state.py](src/client/state.py)文件中的`ApplicationState`对象。

所以从另个角度看，客户端要记录的所有用户状态都应该放到 ApplicationState 的实例里面去，具体请看[main.py](src/client/ui/web/main.py)文件中的`initialize_session_state`函数。
