# 设置 pre-commit

在确保设置好虚拟环境后，运行以下命令：

```bash
pre-commit install
```

具体的 pre-commit 配置请看 [.pre-commit-config.yaml](.pre-commit-config.yaml) 文件。

---

# pytest 测试

运行测试，默认参数请看 [pyproject.toml](pyproject.toml) 文件。

```bash
pytest
```

测试完成后会生成测试覆盖率报告，请用浏览器打开 [index.html](./htmlcov/index.html) 文件。
