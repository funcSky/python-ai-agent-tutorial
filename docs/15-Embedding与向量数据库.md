# Embedding 与向量数据库

Embedding 把文本变成数字向量，让计算机能理解语义相似度。向量数据库负责高效存储和检索这些向量。本章从原理到实战，带你入门 RAG 的核心基础设施。

## Embedding 是什么

想从一堆书中找和"机器学习"最相关的。关键词匹配不准确——"深度学习"和"神经网络"关键词不同但语义接近。

Embedding 模型把语义相近的文本映射到向量空间中相邻位置：

```text
"猫"      → [0.12, -0.45, 0.78, ...]   (768维向量)
"小猫"    → [0.13, -0.43, 0.79, ...]   ← 和"猫"很近
"狗"      → [0.11, -0.47, 0.75, ...]   ← 也较近
"汽车"    → [-0.56, 0.23, -0.12, ...]  ← 很远
```

计算向量之间距离就能找到语义最接近的内容。

## sentence-transformers（本地运行）

```python
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

model = SentenceTransformer("BAAI/bge-small-zh-v1.5")

sentences = [
    "深度学习是机器学习的一个分支",
    "今天天气很好，适合出去玩",
    "神经网络可以处理图像识别任务",
]

embeddings = model.encode(sentences, normalize_embeddings=True)
print(embeddings.shape)  # (3, 512)

sim_matrix = cosine_similarity(embeddings)
print(sim_matrix)
# [[1.00, 0.12, 0.74],
#  [0.12, 1.00, 0.03],
#  [0.74, 0.03, 1.00]]
```

常用中文模型：

| 模型 | 维度 | 特点 |
|------|------|------|
| `BAAI/bge-small-zh-v1.5` | 512 | 轻量，适合本地开发 |
| `BAAI/bge-large-zh-v1.5` | 1024 | 精度更高，资源消耗更大 |

## OpenAI Embedding API

```python
from openai import OpenAI

client = OpenAI()
response = client.embeddings.create(
    model="text-embedding-3-small",
    input=["深度学习是什么？"],
)
embedding = response.data[0].embedding
print(len(embedding))  # 1536
```

模型对比：

| 模型 | 维度 | 价格 |
|------|------|------|
| `text-embedding-3-small` | 512/1536 | $0.02/1M tokens |
| `text-embedding-3-large` | 256/1024/3072 | $0.13/1M tokens |

可指定 `dimensions=512` 降维节省存储。

## DeepSeek Embedding API

```python
from openai import OpenAI

client = OpenAI(api_key="your-key", base_url="https://api.deepseek.com")

response = client.embeddings.create(
    model="deepseek-chat",
    input=["什么是人工智能？", "今天吃什么？"],
)
for item in response.data:
    print(f"Index {item.index}: {len(item.embedding)} 维")
```

专用 embedding 场景建议使用 BGE 系列或 OpenAI embedding API。

## ChromaDB 入门

轻量级开源向量数据库，适合本地开发：

```bash
pip install chromadb
```

```python
import chromadb

client = chromadb.Client()  # 内存模式
# 或 client = chromadb.PersistentClient(path="./chroma_data")

collection = client.create_collection(name="my_docs")

collection.add(
    documents=[
        "Python 是一门易学的编程语言，适合初学者。",
        "深度学习使用神经网络进行模式识别。",
        "今天天气晴朗，适合户外运动。",
    ],
    metadatas=[
        {"source": "python_intro.md", "topic": "编程"},
        {"source": "deep_learning.md", "topic": "AI"},
        {"source": "weather.md", "topic": "生活"},
    ],
    ids=["doc1", "doc2", "doc3"],
)
```

### 向量检索

```python
results = collection.query(
    query_texts=["机器学习和神经网络有什么关系？"],
    n_results=2,
)

for i, doc in enumerate(results["documents"][0]):
    distance = results["distances"][0][i]
    metadata = results["metadatas"][0][i]
    print(f"Score: {1 - distance:.3f} | {doc}")
    print(f"  Metadata: {metadata}\n")
```

输出：

```text
Score: 0.750 | 深度学习使用神经网络进行模式识别。
  Metadata: {'source': 'deep_learning.md', 'topic': 'AI'}
Score: 0.350 | Python 是一门易学的编程语言，适合初学者。
  Metadata: {'source': 'python_intro.md', 'topic': '编程'}
```

### 自定义 Embedding Function

```python
from chromadb.utils import embedding_functions

ef = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="BAAI/bge-small-zh-v1.5",
)
collection = client.create_collection(name="zh_docs", embedding_function=ef)
```

## 相似度计算

余弦相似度（最常用）：

```python
import numpy as np

def cosine_similarity(a: list[float], b: list[float]) -> float:
    a_np, b_np = np.array(a), np.array(b)
    return np.dot(a_np, b_np) / (np.linalg.norm(a_np) * np.linalg.norm(b_np))
```

欧氏距离（值越小越相似）：

```python
def euclidean_distance(a: list[float], b: list[float]) -> float:
    return np.sqrt(np.sum((np.array(a) - np.array(b)) ** 2))
```

- 余弦相似度：关注方向（语义），文本 embedding 最常用。
- 欧氏距离：关注绝对位置差。
- 点积：向量归一化时等价于余弦相似度。

## Metadata 过滤

语义检索基础上，metadata 过滤大幅提升精度：

```python
# 按来源过滤
results = collection.query(
    query_texts=["如何入门编程"], n_results=3,
    where={"source": "python_intro.md"},
)

# 按话题过滤
results = collection.query(
    query_texts=["什么是神经网络"], n_results=3,
    where={"topic": "AI"},
)

# 复合条件
results = collection.query(
    query_texts=["图像识别"], n_results=3,
    where={"$and": [{"topic": "AI"}, {"created_at": {"$gte": "2026-01-01"}}]},
)

# 按文档内容过滤
results = collection.query(
    query_texts=["深度学习"], n_results=3,
    where_document={"$contains": "神经网络"},
)
```

生产环境 metadata 示例：

```python
collection.add(
    documents=[...],
    metadatas=[{
        "source": "product_manual.md",
        "product_id": "SKU-001",
        "version": "2.3",
        "language": "zh",
        "chunk_index": 0,
        "access_level": "public",
    }],
    ids=[...],
)
```

## 完整 RAG 流程

```text
                    ┌─────────────┐
文档 ──> 切分 ──> Embedding ──> │ 向量数据库   │
                                └──────┬──────┘
用户问题 ──> Embedding ──> 检索 ──────┘
                                       ▼
                              相关片段 + 问题 ──> LLM ──> 答案
```

```python
def rag_pipeline(question: str, collection, llm_client, top_k: int = 3):
    results = collection.query(query_texts=[question], n_results=top_k)
    context_parts = []
    for i, doc in enumerate(results["documents"][0]):
        source = results["metadatas"][0][i].get("source", "unknown")
        context_parts.append(f"[来源: {source}]\n{doc}")
    context = "\n\n---\n\n".join(context_parts)

    response = llm_client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": f"根据以下参考资料回答。找不到答案时请明确说明。\n\n{context}"},
            {"role": "user", "content": question},
        ],
        temperature=0.3,
    )
    return response.choices[0].message.content
```

## 性能优化建议

1. **批量 embedding**：`model.encode(docs, batch_size=32)` 远快于逐条。
2. **缓存 embedding**：固定文档只计算一次。
3. **选择合适维度**：512 维通常够用，1024 维更慢。
4. **分块策略**：300-1000 token/chunk，保留段落完整性和 overlap。
5. **混合检索**：语义检索 + 关键词 + metadata 过滤更可靠。

## 延伸阅读

- 08-RAG知识库Agent.md：从 embedding 到完整 RAG 系统实现。
- 03-DeepSeek-Agent实战.md：DeepSeek API embedding 调用方式。
- 05-LangGraph工作流Agent.md：在 LangGraph 中集成向量检索。
