# 开发文档

本文档旨在为参与本项目开发的团队成员提供指引。请在开始工作前仔细阅读。

## 目录

-   [开发文档](#开发文档)
    -   [目录](#目录)
    -   [开发流程总览](#开发流程总览)
    -   [一、开发前：环境准备](#一开发前环境准备)
        -   [安装 Python](#安装-python)
        -   [安装 uv](#安装-uv)
        -   [创建并激活虚拟环境](#创建并激活虚拟环境)
        -   [安装项目依赖](#安装项目依赖)
        -   [创建服务端数据库](#创建服务端数据库)
        -   [创建自签名证书](#创建自签名证书)
        -   [创建配置文件](#创建配置文件)
    -   [二、开发中：编码与协作](#二开发中编码与协作)
        -   [任务分工与模块指引](#任务分工与模块指引)
            -   [测试开发](#测试开发)
                -   [测试类型](#测试类型)
                -   [理解测试配置](#理解测试配置)
                -   [Fixtures (测试固件)](#fixtures-测试固件)
                -   [编写测试时的建议](#编写测试时的建议)
                -   [压力测试](#压力测试)
            -   [Redis 服务端数据库缓存开发](#redis-服务端数据库缓存开发)
                -   [开发目标](#开发目标)
                -   [开发步骤](#开发步骤)
                -   [参考](#参考)
            -   [Streamlit-客户端界面开发](#streamlit-客户端界面开发)
                -   [核心概念](#核心概念)
                -   [代码结构与数据流](#代码结构与数据流)
                -   [开发指引](#开发指引)
        -   [Git 工作流程](#git-工作流程)
            -   [代码提交](#代码提交)
            -   [推送与拉取请求 (PR)](#推送与拉取请求-pr)
    -   [三、开发后：代码质量保障](#三开发后代码质量保障)
        -   [运行 Pre-commit 钩子](#运行-pre-commit-钩子)
        -   [运行测试](#运行测试)
        -   [代码审查与合并](#代码审查与合并)

## 开发流程总览

为了确保开发过程的顺利和代码的高质量，我们遵循以下基本流程：

1.  **环境准备**: 配置本地开发环境。
2.  **领任务与开发**: 根据任务分工，进行相应模块的开发。
3.  **提交与推送**: 使用 Git 规范地提交代码，并将特性分支推送到远程仓库。
4.  **创建拉取请求 (Pull Request)**: 请求团队成员审查你的代码。
5.  **质量检查**: 运行所有 Pre-commit 钩子和测试，确保代码质量。
6.  **合并代码**: 在所有检查通过后，将代码合并到 develop 分支。

这个流程是一个循环，我们会根据项目进展和反馈持续迭代和优化。

## 一、开发前：环境准备

在开始任何编码工作之前，你需要正确设置你的本地开发环境。

### 安装 Python

本项目需要 **Python 3.12**。
如果您尚未安装 Python 3.12，可以从 [python.org](https://www.python.org/downloads/) 下载，或使用像 `pyenv` 这样的版本管理器。正如 `.python-version` 文件所示，本项目配置为专门使用 Python 3.12。

### 安装 uv

本项目使用 `uv` 进行包管理。如果你还没有安装 `uv`，请按照 [官方 `uv` 文档](https://github.com/astral-sh/uv) 中的说明进行安装。或者也可以用`python venv`来创建虚拟环境。

### 创建并激活虚拟环境

导航到项目根目录并运行以下命令：

```bash
uv venv
source .venv/bin/activate  # Windows 用户请使用 .venv\Scripts\activate
```

或者（没有`uv`）:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows 用户请使用 .venv\Scripts\activate
```

### 安装项目依赖

激活虚拟环境后，安装项目依赖项，包括开发依赖项：

```bash
uv pip install -e ".[dev]"
```

或者：

```bash
pip install -e ".[dev]"
```

此命令以可编辑模式 (`-e`) 安装项目，并同时安装 `pyproject.toml` 文件中 `[project.optional-dependencies.dev]` 下列出的可选依赖项。

### 创建服务端数据库

在项目的根目录新建一个文件`chat_server.db`。这个时候数据库是空的。如果你想要开发快一点，你可以用`scripts/seed.py`来批量注册一些测试用户。

```bash
python scripts/seed.py
```

这个脚本会注册 5 个用户，用户名分别是`user_0001`到`user_0005`，密码是`password1`到`password5`。

### 创建自签名证书

因为项目的服务端采用 TLS 加密，必须要有 CA 证书。

如果你是 macOS 或者 linux，请运行：

```
bash ./scripts/generate_tls.sh
```

如果你是 Windows 客户端，在 PowerShell 中运行：

```
.\scripts\Generate-SelfSignedCert.ps1
```

如果遇到执行策略问题，可以临时允许：

```
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process

.\scripts\Generate-SelfSignedCert.ps1
```

最后的结果是`certs`目录下生成了`server.crt`、`server.key`这些文件。

> 我没有 windows 电脑，所以如果上面的脚本运行失败，你们可以跳过。

### 创建配置文件

`configs/`目录下有`client.example.toml`和`server.example.toml`两个文件。

你可以把它们复制一份，然后重命名为`client.toml`和`server.toml`

## 二、开发中：编码与协作

环境准备就绪后，就可以开始编码了。

### 任务分工与模块指引

本节将为你提供参与项目不同模块开发的详细指引。请仔细阅读与你任务相关的部分。

#### 测试开发

项目的测试目标是确保代码质量和功能稳定性。我们主要使用 `pytest`进行测试。

##### 测试类型

-   **单元测试 (`@pytest.mark.unit`)**: 针对代码中的最小可测试单元（如单个函数、方法或类）进行。这些测试应该快速、独立，不依赖外部系统（例如数据库或网络）。
    -   **目标**：验证每个小组件是否按预期工作。
    -   **位置**: 通常与被测试的模块放在同一个目录下的 `tests` 子目录中，或者在统一的 `tests/unit` 目录下。
-   **集成测试 (`@pytest.mark.integration`)**: 测试多个组件或模块协同工作的情况。这可能涉及到模拟的外部依赖，例如使用内存数据库或模拟的服务器响应。
    -   **目标**: 验证不同部分组合在一起时是否能正确交互。
    -   **位置**: 通常在 `tests/integration` 目录下。
-   **端到端测试 (`@pytest.mark.e2e`)**: (未来规划) 测试整个应用程序的完整流程，从用户界面到后端服务和数据库。
-   **其他标记**:
    -   `@pytest.mark.slow`: 用于标记执行时间较长的测试。
    -   `@pytest.mark.asyncio`: 用于标记需要 `asyncio` 事件循环的异步测试。
    -   `@pytest.mark.db`: 用于标记需要与数据库交互的测试 (通常是集成测试)。

你可以在 `pyproject.toml` 文件的 `[tool.pytest.ini_options.markers]` 部分查看所有可用的标记及其描述。

##### 理解测试配置

-   **配置文件**:
    -   `pyproject.toml`: 在 `[tool.pytest.ini_options]` 部分定义了 `pytest` 的基本配置，如测试路径 (`testpaths`)、日志捕获器 (`logot_capturer`) 以及默认执行参数 (`addopts`)，例如覆盖率报告生成。
    -   `src/common/config.py`: 定义了应用程序的配置模型 (例如 `ClientConfig`, `ServerConfig`)。测试中可能会加载或模拟这些配置。
    -   `tests/common/test_config.py`: 包含与配置加载和处理相关的测试。你可以参考此文件了解如何在测试中处理配置。

##### Fixtures (测试固件)

`pytest`的 `fixtures` 是一种强大的功能，用于为测试提供固定的基线环境或数据。它们帮助你编写更简洁、更模块化的测试。

-   **定义**: Fixtures 使用 `@pytest.fixture` 装饰器定义。
-   **作用**:
    -   **依赖注入**: Fixtures 可以被测试函数或其他 fixtures 作为参数请求，`pytest`会自动提供它们。
    -   **设置/拆卸**: Fixtures 可以执行设置代码（在测试运行前）和拆卸代码（在测试运行后），例如创建临时文件、初始化数据库表、启动模拟服务等。
    -   **作用域**: Fixtures 可以有不同的作用域（如 `function`, `class`, `module`, `session`），决定了它们被创建和销毁的频率。
-   **示例**: 在 `tests/common/test_config.py` 中，`mock_valid_client_config` 和 `mock_valid_server_config` 就是 fixtures，它们提供了模拟的配置文件内容，供测试加载配置的函数使用。`monkeypatch` 是 `pytest` 内置的一个 fixture，用于在测试期间安全地修改或替换模块、类或函数。

##### 编写测试时的建议

-   **清晰命名**: 测试函数名应清晰描述其测试的目的。
-   **独立性**: 测试应尽可能独立，一个测试的失败不应影响其他测试。
-   **覆盖率**: 努力提高代码覆盖率，但更要注重测试的质量而非数量。检查 `htmlcov/index.html` 来查看当前的测试覆盖率报告。
-   **模拟依赖**: 对于单元测试，使用 `pytest-mock` (例如 `mocker` fixture) 来模拟外部依赖，确保测试的隔离性和速度。
-   **可读性**: 编写易于理解和维护的测试代码。

##### 压力测试

压力测试用于评估系统在重负载下的性能和稳定性。

-   **位置**: 所有压力测试脚本都位于 `scripts/stress` 目录下。
-   **主入口**: `scripts/stress/start.py` 是运行压力测试的命令行工具。
-   **运行方式**:
    ```bash
    python scripts/stress/start.py <scenario_name> [options]
    ```
    -   `<scenario_name>`: 要运行的测试场景的名称 (例如 `login`)。可用的场景定义在 `start.py` 的 `SCENARIO_MAP` 中。
    -   `[options]`: 可以通过命令行参数调整测试行为，例如：
        -   `--config_file`: 指定客户端配置文件。
        -   `--num_clients`: 并发客户端数量。
        -   `--duration_sec`: 测试持续时间。
        -   `--server_host`, `--server_port`: 覆盖配置文件中的服务器地址和端口。
        -   更多选项请通过 `python scripts/stress/start.py --help` 查看。
-   **核心逻辑**:
    -   `scripts/stress/base_scenario.py`: 定义了压力测试场景的基类 `StressTestScenario`。所有具体的测试场景都应继承此类。
    -   每个场景 (`scripts/stress/scenarios/`) 实现具体的测试逻辑，例如模拟大量用户并发登录、发送消息等。
    -   测试结果会生成报告 (默认为 `stress_test_report.json`)。
-   **开发新场景**:
    1.  在 `scripts/stress/scenarios/` 目录下创建一个新的 Python 文件，例如 `my_new_scenario.py`。
    2.  在该文件中定义一个继承自 `StressTestScenario` 的新类。
    3.  实现 `setup`, `execute_iteration`, 和 `teardown` 方法。
    4.  在 `scripts/stress/start.py` 的 `SCENARIO_MAP` 中注册你的新场景。

**TODO**: 上面的这个只是我暂时设计的结构，你可以自由调整。

#### Redis 服务端数据库缓存开发

为了提升性能，我们计划引入 Redis 作为服务端数据库的缓存层。python 用 https://github.com/redis/redis-py?tab=readme-ov-file#installation 这个库来和 redis 交互。

##### 开发目标

-   **判断逻辑**: 在服务端启动时（具体为 `src/server/app.py` 文件中的 `_initialize_storage` 函数），需要实现逻辑来判断 Redis 服务是否可用。
    -   如果 Redis 服务可用（例如，通过配置文件中的 `redis_url` 可以成功连接），则应用程序应使用一个包含 Redis 缓存功能的存储服务。
    -   如果 Redis 服务不可用或未配置，则应回退到直接使用 SQLite 数据库的存储服务 (`DatabaseStorageService`)。
-   **代码位置**:
    -   主要的缓存逻辑实现应在 `src/server/database/storage.py` 文件中。你可能需要创建一个新的类，例如 `RedisCachedStorageService`，它包装 `DatabaseStorageService` 并添加缓存行为。
    -   这个新的缓存服务类需要实现 `IStorage` 接口中定义的所有方法。对于写操作（如 `create_user`, `update_user_last_login`），数据应同时写入 Redis 缓存和 SQLite 数据库，并确保缓存一致性（例如，更新或删除缓存）。对于读操作（如 `get_user_by_username`），应首先尝试从 Redis 缓存中读取数据；如果缓存未命中，则从 SQLite 读取，并将结果存入缓存以备后续使用。

##### 开发步骤

1.  **环境准备**:
    -   在你的本地开发环境中安装并运行 Redis 服务。
    -   确保你的 `ServerConfig` (在 `src/common/config.py` 中定义) 包含 Redis 连接所需的配置项，例如 `redis_url`。
2.  **实现 Redis 连接与健康检查**:
    -   在 `_initialize_storage` (位于 `src/server/app.py`)中，尝试连接到 `config.storage.redis_url`。
    -   如果连接成功，则实例化并返回你的 `RedisCachedStorageService`。
    -   如果连接失败或 `redis_url` 未提供，则记录警告并返回 `DatabaseStorageService` 的实例。
3.  **创建 `RedisCachedStorageService`**:
    -   在 `src/server/database/storage.py` 中创建新类 `RedisCachedStorageService` (或类似名称)。
    -   该类应接受一个 `DatabaseStorageService` 实例 (作为底层数据库的访问方式) 和 Redis 连接信息/客户端实例作为构造参数。
    -   实现 `IStorage` 接口的所有方法。
4.  **实现缓存逻辑**:
    -   **写操作**: 对于创建、更新或删除数据的操作，首先在底层数据库执行操作，成功后再更新 Redis 缓存。考虑缓存失效策略（例如，删除相关缓存条目）。
    -   **读操作**: 对于读取数据的操作，首先检查 Redis 缓存。
        -   **缓存命中**: 如果数据在缓存中，直接返回缓存数据。
        -   **缓存未命中**: 从底层数据库读取数据，将数据存入 Redis 缓存，然后返回数据。
    -   **缓存键设计**: 设计合理的 Redis 缓存键，确保唯一性并易于管理。例如，获取用户信息可以用 `user:<user_id>` 或 `user:username:<username>`。
    -   **序列化/反序列化**: 从 Pydantic 模型到 Redis 存储格式（如 JSON 字符串）以及反向的转换。
    -   **过期时间 (TTL)**: 为缓存条目设置合理的过期时间，以避免数据陈旧。
5.  **测试**:
    -   编写单元测试来验证缓存逻辑的正确性（缓存命中、未命中、写操作的缓存更新/失效）。
    -   编写集成测试来确保在 Redis 可用和不可用两种情况下，服务都能正常工作。

##### 参考

你可以参考项目文档中提到的"昨天发给你的旧的版本的代码"来获取关于早期 Redis 实现的一些思路，但请注意，你需要根据当前的 `IStorage` 接口和项目结构进行适配和改进。

#### Streamlit-客户端界面开发

客户端界面使用 Streamlit 构建，提供用户交互功能。

##### 核心概念

-   **Streamlit**: 一个用于快速创建数据应用的 Python 框架。其核心思想是通过简单的 Python 脚本生成交互式 Web 界面。你需要熟悉其基本组件 (如 `st.button`, `st.text_input`, `st.chat_message` 等) 和布局机制 (`st.sidebar`, `st.columns` 等)。
-   **Session State (`st.session_state`)**: Streamlit 的核心机制之一，用于在用户的多个交互之间（例如，点击按钮、刷新页面部分内容）保持状态。**非常重要**：客户端要记录的所有用户状态、临时数据、操作标志等，都应该存储在 `st.session_state` 中。
    -   `src/client/ui/web/main.py` 文件中的 `initialize_session_state` 函数负责在应用启动时初始化 `st.session_state` 中的必要键。

##### 代码结构与数据流

1.  **入口点**:

    -   `src/client/ui/web/main.py`: 是 Streamlit 应用的主入口。
        -   `main_entry()`: 命令行启动时的入口，负责加载配置、设置日志并调用 `run_streamlit_ui`。
        -   `run_streamlit_ui()`: 实际通过 `subprocess` 启动 Streamlit 服务。
        -   `main()`: Streamlit 应用的主函数，在 `streamlit run` 时执行。这里进行页面配置、初始化 `st.session_state`、设置自动刷新、并根据认证状态导航到不同页面。
    -   页面导航使用 `st.navigation`，根据用户是否已认证 (`st.session_state.authenticated`) 显示不同的页面集（如登录/注册页 vs. 聊天页）。

2.  **页面模块**:

    -   各个页面（如登录、注册、私聊、群聊、设置）分别实现在 `src/client/ui/web/pages/` 目录下的独立 Python 文件中 (例如 `login_page.py`, `private_chat_page.py`)。
    -   每个页面文件通常包含一个主函数，该函数负责渲染该页面的 UI 元素并处理用户交互。

3.  **状态管理与后端交互**:

    -   `src/client/state.py` -> `ApplicationState` 类:
        -   这是客户端的核心状态存储。它包含了用户的认证信息、私聊会话、群聊信息、消息列表、用户状态等。
        -   `ApplicationState` 是线程安全的，并提供了一个通知系统 (`add_notification_listener`)，允许 UI 组件在状态变更时得到通知并刷新。
    -   `src/client/core/client.py` -> `ClientCore` 类:
        -   封装了与服务器通信的核心逻辑，包括连接管理、消息收发、认证、聊天操作等。
        -   UI 层不直接进行网络通信，而是通过调用 `ClientCore` 实例的方法来发起操作（例如 `client_core.login(username, password)` 或 `client_core.send_private_chat_message(recipient_id, message)`)。
    -   `src/client/ui/web/services/state_manager.py`:
        -   `setup_client_core()`: 在 Streamlit `main()` 中调用，用于初始化 `ClientCore` 实例并将其存储在 `st.session_state.client_core` 中。同时，它会从配置文件加载配置，并把 `ApplicationState` 的实例 (`st.session_state.app_state`) 传递给 `ClientCore`。
        -   它还会注册一个回调函数到 `ApplicationState` 的通知系统，以便在 `ApplicationState` 中的数据发生变化时（例如收到新消息、用户状态更新），能够触发 Streamlit 界面的重新渲染 (`st.rerun()`)。
        -   `check_authentication_state()`: 检查 `app_state` 中的认证状态，并相应更新 `st.session_state.authenticated`，可能触发 `st.rerun()` 以切换页面。

4.  **用户操作流程 (示例：发送消息)**:
    1.  用户在 Streamlit 界面的输入框中输入消息并点击"发送"按钮 (例如，在 `private_chat_page.py` 中)。
    2.  按钮的回调函数被触发。
    3.  该回调函数会从 `st.session_state` 中获取 `client_core` 实例。
    4.  调用 `client_core.send_private_chat_message(recipient_id, message_text)`。
    5.  `ClientCore` 中的 `PrivateChatService` 会构造相应的协议消息，并通过 `ConnectionManager` 将消息发送到服务器。
    6.  当服务器确认消息已发送或有新消息到达时，服务器会向客户端发送通知。
    7.  `ClientCore` 的 `_dispatch_message` 方法接收到服务器消息，并将其分发给相应的处理器 (例如 `PrivateChatHandler`)。
    8.  处理器更新 `ApplicationState` (`st.session_state.app_state`) 中的数据（例如，将新消息添加到聊天记录中）。
    9.  `ApplicationState` 的更新会触发其通知机制。
    10. `state_manager.py` 中注册的回调函数被调用，执行 `st.rerun()`。
    11. Streamlit 重新执行 `main()` 函数以及当前页面的渲染函数，UI 随之更新以显示新消息。

##### 开发指引

-   **状态驱动**: 始终通过修改 `st.session_state.app_state` (间接通过 `ClientCore` 的操作) 来更新数据，然后依赖通知机制和 `st.rerun()` 来刷新 UI。避免直接在页面渲染函数中进行复杂的逻辑计算或网络请求，这些应由 `ClientCore` 处理。
-   **操作状态**: 对于需要时间的操作（如登录、发送消息），使用 `st.session_state` 中的标志位（例如 `st.session_state.operation_pending = True`）来禁用按钮或显示加载指示器，防止用户重复操作。操作完成后清除这些标志。`src/client/ui/web/utils/session.py` 中的 `clear_operation_state` 和 `OPERATION_TIMEOUT_SECONDS` 可供参考。
-   **错误处理**: `ClientCore` 和 `ApplicationState` 会处理和记录错误。UI 层面需要检查 `st.session_state.app_state.get_last_error()` 并在适当时机向用户显示错误信息 (例如使用 `st.error()`)。
-   **模块化**: 将不同页面的逻辑分离到各自的文件中。对于通用的 UI 组件或辅助函数，可以考虑在 `src/client/ui/web/components/` 或 `src/client/ui/web/utils/` 中创建。

通过理解以上结构和流程，你应该能够更有效地在 Streamlit 客户端界面上进行开发和添加新功能。

### Git 工作流程

规范的 Git 工作流程对于团队协作至关重要。

#### 代码提交

-   **提交频率**: 建议进行小而频繁的提交，每次提交都应包含一个逻辑上完整的改动。
-   **提交信息**: 提交信息请用**英语**，并且尽可能规范。请参考 [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) 约定。内容应该清晰描述本次提交的改动，而不是含糊的 "fix bug"、"add feature" 等。
    -   例如: `feat: add user registration endpoint` 或 `fix: correct password validation logic`。
-   **原子性**: 每次提交应尽量只包含相关的更改。如果同时修改了多个不相关的功能，请将它们分成多次提交。
-   **分支管理**:
    -   始终从最新的主开发分支（例如 `main` 或 `develop`）创建新的特性分支 (feature branch)。
    -   分支名称应具有描述性，例如 `feature/user-authentication` 或 `fix/login-form-bug`。
    -   避免直接向主开发分支提交代码。

#### 推送与拉取请求 (PR)

1.  **推送分支**: 完成本地开发和提交后，将你的特性分支推送到远程仓库：
    ```bash
    git push origin your-feature-branch-name
    ```
2.  **创建拉取请求 (Pull Request)**:
    -   在代码托管平台（如 GitHub, GitLab）上，为你推送的特性分支创建一个拉取请求 (PR)，目标分支是 develop 分支。
    -   PR 的标题和描述应清晰说明你在这个 PR 中做了什么，完成了什么功能/添加了什么测试等等。

## 三、开发后：代码质量保障

在代码合并到主分支之前，必须确保其质量。

### 运行 Pre-commit 钩子

本项目使用 `pre-commit` 钩子来自动化代码质量检查。

-   **安装**: 在首次克隆项目并设置好虚拟环境后，运行以下命令来安装 pre-commit 钩子：
    ```bash
    pre-commit install
    ```
-   **自动运行**: Pre-commit 钩子会在每次执行 `git commit` 时自动运行。
    -   具体的 pre-commit 配置请看 `.pre-commit-config.yaml` 文件。本项目使用 `ruff` 进行代码检查和格式化，并使用 `pyright` 进行类型检查。
-   **手动运行**: 你也可以手动运行 pre-commit 钩子检查所有文件：
    ```bash
    pre-commit run --all-files
    ```
-   **处理失败**: 如果你的某次提交因为 pre-commit 检查失败而无法完成，请仔细阅读错误信息，修复代码中的类型错误或代码风格问题，然后重新 `git add` 并 `git commit`。
-   **跳过检查 (不推荐)**: 如果你确信某次提交确实无法或无需通过 `pre-commit`（例如，合并冲突解决），可以使用 `git commit --no-verify` 来跳过检查。**请谨慎使用此选项。**

### 运行测试

全面的测试是保证代码质量的关键。

-   **运行所有测试**:
    ```bash
    pytest
    ```
    默认参数请看 `pyproject.toml` 文件中的 `[tool.pytest.ini_options]` 部分。
-   **测试覆盖率**: 测试完成后会在项目根目录下生成 `htmlcov/` 目录，其中包含测试覆盖率报告。可以用浏览器打开 `htmlcov/index.html` 文件查看。我们的目标是逐步提高测试覆盖率。
-   **提交前运行**: 推荐在每次提交代码或创建 PR 前都完整运行一次测试，确保你的改动没有意外破坏原有功能。
-   **处理失败**: 如果你发现 `pytest` 运行不通过：
    -   首先检查是否与你最近的改动有关。
    -   如果确信与自己的改动无关，请在微信上@我。

### 代码审查与合并

略：你们所有的开发工作只要提交了 PR 后就好了，我会来审查。
