# ChromaDB RAG（向量数据库检索增强生成）

使用 ChromaDB 做持久化向量存储，结合 DeepSeek 实现带来源引用的 RAG 问答。

## 功能

- 10 条中文商品政策文档写入 ChromaDB 持久化存储（`chroma_data/`）
- `sentence-transformers` 本地 embedding，不依赖外部 API
- `add_document` / `delete_document` 动态管理文档
- `search_policies` 支持按 `category` metadata 过滤检索
- `rag_qa` 检索 → DeepSeek 生成 → 带来源引用的回答
- 结果包含 `ok/data/error` 标准化格式

## 依赖

```bash
pip install chromadb
```

或已在根目录 `requirements.txt` 中。

## 运行

```bash
# 首次运行会自动下载 embedding 模型和创建 chroma_data/ 目录
python examples/17_chromadb_rag/main.py
```

## 关键点

1. `PersistentClient` 持久化存储，重启不会丢失向量数据
2. `get_or_create_collection` 确保幂等，多次运行不会重复创建
3. `SentenceTransformerEmbeddingFunction` 自动处理 embedding，无需手动 encode
4. metadata 过滤（`where={"category": "物流"}`）在语义检索基础上进一步精确筛选
5. 每次运行先清空集合再重新索引，保证可重复测试
6. RAG 回答末尾要求 LLM 注明引用来源的政策名称

## 输出示例

```
用户: 买了手机用了半年坏了怎么办？
客服: 根据电子产品保修政策，手机享有一年免费保修服务。
保修期内非人为损坏可免费维修。建议您联系售后...
引用来源: 电子产品保修政策
```
