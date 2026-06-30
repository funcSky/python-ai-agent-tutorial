#!/bin/bash
# Agent Score — 一键初始化脚本
# 用法: bash setup.sh

set -e

echo "========================================="
echo "  Python AI Agent 零基础到精通教程"
echo "  环境初始化"
echo "========================================="
echo ""

# 检测 Python
if command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo "❌ 未找到 Python。请先安装 Python 3.12+。"
    echo "   Mac: brew install python@3.12"
    echo "   Win: https://www.python.org/downloads/"
    echo "   Linux: sudo apt install python3"
    exit 1
fi

echo "✅ Python: $($PYTHON --version)"

# 创建虚拟环境
if [ ! -d ".venv" ]; then
    echo ""
    echo "📦 创建虚拟环境..."
    $PYTHON -m venv .venv
    echo "✅ .venv 创建完成"
else
    echo "✅ .venv 已存在，跳过"
fi

# 激活虚拟环境
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
elif [ -f ".venv/Scripts/activate" ]; then
    source .venv/Scripts/activate
fi

# 升级 pip
echo ""
echo "📦 升级 pip..."
pip install --upgrade pip -q

# 安装依赖
echo ""
echo "📦 安装依赖（可能需要几分钟）..."
pip install -r requirements.txt -q
echo "✅ 依赖安装完成"

# 创建 .env 模板
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ""
    echo "📝 已创建 .env 文件（从 .env.example 复制）"
    echo "   请编辑 .env 填入你的 DeepSeek API key"
    echo "   免费注册: https://platform.deepseek.com"
else
    echo "✅ .env 已存在，跳过"
fi

# 运行测试
echo ""
echo "🧪 运行基础测试..."
if $PYTHON -m unittest tests.test_examples -q 2>/dev/null; then
    echo "✅ 测试通过"
else
    echo "⚠️  部分测试需要 API key，无 key 时跳过即可"
fi

echo ""
echo "========================================="
echo "  ✅ 初始化完成！"
echo "========================================="
echo ""
echo "启动在线课程："
echo "  python -m http.server 8000"
echo ""
echo "然后浏览器打开：http://localhost:8000/index.html"
echo ""
echo "运行第一个示例（无需 API key）："
echo "  python examples/01_pure_python_agent/main.py"
echo ""
echo "需要 API key 的示例请先编辑 .env 文件。"
echo ""
