# 为 Whisper 做贡献

首先，感谢您抽出时间做出贡献！ 🎉

以下是为 Whisper 做贡献的一系列准则。这些主要是指导方针，而不是规则。请运用您的最佳判断，并随时在拉取请求中对本文档提出更改建议。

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

在提交任何更改之前，请确保运行这些钩子：

```bash
pre-commit run --all-files
```

这将自动格式化您的代码并检查代码风格错误和类型问题。

---

## 运行测试

运行测试，默认参数请看 [pyproject.toml](pyproject.toml) 文件中的 `[tool.pytest.ini_options]`部分。

```bash
pytest
```

测试完成后会生成测试覆盖率报告，请用浏览器打开 [htmlcov/index.html](./htmlcov/index.html) 文件。
