#!/bin/bash
# 打包脚本：生成可发布的源码包
# 用法: bash package.sh

set -e

PROJECT="agent-score"
VERSION=$(date +%Y%m%d)
ZIPNAME="${PROJECT}-${VERSION}.zip"
TMPDIR=$(mktemp -d)
DEST="${TMPDIR}/${PROJECT}"

echo "📦 打包 ${PROJECT}..."
echo ""

# 复制项目文件（排除不需要发布的）
mkdir -p "$DEST"
rsync -av --progress \
  --exclude '.venv' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude '.DS_Store' \
  --exclude '.hermes' \
  --exclude 'plans' \
  --exclude 'agent_trace.jsonl' \
  --exclude 'cs_agent.log' \
  --exclude 'eval_report.md' \
  --exclude 'chroma_data' \
  --exclude '*.zip' \
  ./ "$DEST/"

echo ""
echo "📦 创建 ${ZIPNAME}..."
cd "$TMPDIR"
zip -r "${ZIPNAME}" "$PROJECT" > /dev/null
mv "${ZIPNAME}" "$OLDPWD/"
cd "$OLDPWD"

# 清理
rm -rf "$TMPDIR"

SIZE=$(du -h "${ZIPNAME}" | cut -f1)
echo ""
echo "✅ 打包完成: ${ZIPNAME} (${SIZE})"
echo ""
echo "包含内容："
echo "  📚 31 章文档"
echo "  💻 28 个可运行示例"
echo "  🌐 在线课程网页"
echo "  🧪 50 个单元测试"
echo "  🐳 Docker 部署配置"
echo "  📋 Makefile"
echo ""
echo "解压后进入目录，运行："
echo "  python -m venv .venv && source .venv/bin/activate"
echo "  pip install -r requirements.txt"
echo "  python -m http.server 8000"
