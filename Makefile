.PHONY: venv install test test-verbose clean lint docs \
        run-01 run-02 run-03 run-04 run-05 run-06 all

PYTHON := python3
VENV   := .venv
PIP    := $(VENV)/bin/pip
PY     := $(VENV)/bin/python

# ── 环境 ────────────────────────────────────────────────────────────
venv:
	$(PYTHON) -m venv $(VENV)
	@echo "虚拟环境已创建: $(VENV)"
	@echo "激活: source $(VENV)/bin/activate"

install: venv
	$(PIP) install -r requirements.txt
	@echo "依赖安装完成"

# ── 测试 ────────────────────────────────────────────────────────────
test:
	$(PY) -m unittest discover tests

test-verbose:
	$(PY) -m unittest discover tests -v

# ── 清理 ────────────────────────────────────────────────────────────
clean:
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name '*.pyc' -delete 2>/dev/null || true
	@echo "__pycache__ 和 .pyc 已清理"

# ── 语法检查 ────────────────────────────────────────────────────────
lint:
	@for f in $$(find examples -name 'main.py' | sort); do \
		$(PY) -m py_compile $$f && echo "✓ $$f" || echo "✗ $$f"; \
	done
	@$(PY) -m py_compile tests/test_examples.py && echo "✓ tests/test_examples.py" || echo "✗ tests/test_examples.py"
	@echo "语法检查完成"

# ── 文档 ────────────────────────────────────────────────────────────
docs:
	@echo "启动 HTTP 服务: http://localhost:8000"
	@echo "打开浏览器访问 http://localhost:8000/index.html"
	$(PYTHON) -m http.server 8000

# ── 运行基础示例 ────────────────────────────────────────────────────
run-01:
	$(PY) examples/01_pure_python_agent/main.py

run-02:
	$(PY) examples/02_deepseek_sdk_agent/main.py

run-03:
	$(PY) examples/03_langchain_agent/main.py

run-04:
	$(PY) examples/04_langgraph_agent/main.py

run-05:
	$(PY) examples/05_rag_agent/main.py

run-06:
	$(PY) examples/06_multi_agent/main.py

# ── 全量 ────────────────────────────────────────────────────────────
all: install test lint
	@echo "全部步骤完成: install + test + lint"
