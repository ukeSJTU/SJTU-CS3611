# 测试组织结构

本项目使用基于测试对象的扁平化结构，结合 `pytest markers` 进行测试分类和运行控制。

## 目录结构

```plaintext
tests/
├── conftest.py # 全局测试配置和 fixtures
├── client/ # 客户端相关测试
├── server/ # 服务器相关测试
├── utils/ # 工具类测试
├── common/ # 共同模块测试
└── e2e/ # 端到端测试
```

## 测试分类 (使用 pytest markers)

### 核心 Markers

-   `@pytest.mark.unit` - 单元测试：快速、隔离的组件测试
-   `@pytest.mark.integration` - 集成测试：测试组件间交互
-   `@pytest.mark.e2e` - 端到端测试：完整工作流测试

### 辅助 Markers

-   `@pytest.mark.asyncio` - 异步测试
-   `@pytest.mark.db` - 数据库相关测试
-   `@pytest.mark.slow` - 运行时间较长的测试

## 运行测试

```bash
# 运行所有测试
pytest

# 按类型运行
pytest -m unit                    # 只运行单元测试
pytest -m integration            # 只运行集成测试
pytest -m e2e                    # 只运行端到端测试

# 按特性运行
pytest -m db                     # 只运行数据库相关测试
pytest -m asyncio               # 只运行异步测试

# 组合运行
pytest -m "unit or integration"  # 运行单元测试和集成测试
pytest -m "not slow"            # 排除慢测试
pytest -m "db and not e2e"      # 数据库测试但排除端到端测试

# 按模块运行
pytest tests/client/             # 只运行客户端测试
pytest tests/server/database/   # 只运行服务器数据库测试
```

## 测试覆盖率

```bash
# 生成覆盖率报告
pytest --cov=src --cov-report=html --cov-report=term-missing
```

## Marker 使用示例

```python
@pytest.mark.unit
def test_config_validation():
    """单元测试示例"""
    pass

@pytest.mark.integration
@pytest.mark.asyncio
def test_client_server_communication():
    """集成测试示例"""
    pass

@pytest.mark.db
@pytest.mark.asyncio
def test_database_operations():
    """数据库测试示例"""
    pass

@pytest.mark.e2e
@pytest.mark.slow
def test_complete_user_workflow():
    """端到端测试示例"""
    pass
```
