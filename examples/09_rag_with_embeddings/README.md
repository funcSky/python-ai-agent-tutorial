# RAG with Embeddings（向量检索增强生成）

真正的 RAG 流程：使用 `sentence-transformers` 做嵌入，`numpy` 做余弦相似度检索，LLM 基于检索结果生成回答。

## 功能

- 使用 `paraphrase-multilingual-MiniLM-L12-v2` 对 10 条中文商品政策做 embedding
- `VectorStore` 类封装：encode → normalize → cosine similarity → top-K
- 检索 + LLM 生成完整问答流程
- 5 个内置测试用例 + 交互式提问

## 依赖

```bash
pip install sentence-transformers
```

或已在根目录 `requirements.txt` 中添加。

## 运行

```bash
# 首次运行会自动下载 embedding 模型（约 470MB）
python examples/09_rag_with_embeddings/main.py
```

## 关键点

1. `normalize_embeddings=True` 后直接用 dot product 等效余弦相似度
2. 相关性阈值 0.3 过滤不相关文档
3. 上下文以 Markdown 格式注入 system prompt
4. 不依赖 ChromaDB / FAISS，仅用 numpy 实现轻量级向量检索
