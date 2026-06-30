# RAG 知识库 Agent

RAG 让 Agent 能使用外部知识回答问题。它不是简单地把所有文档放进 prompt，而是先检索相关片段。

## RAG 深度路线

学习 RAG 不要只停在“向量库检索”。建议按这个顺序掌握：

1. **文档摄取**：收集 Markdown、PDF、网页或业务文档，清洗目录、页眉、重复段落和无效字符。
2. **chunk 设计**：按标题、段落和语义单元切分，保留 overlap、来源、章节、更新时间和权限 metadata。
3. **embedding 与向量检索**：把 chunk 转成向量，用相似度找候选片段；必要时加关键词、metadata 过滤。
4. **rerank 与上下文组装**：对候选片段重排，控制 top_k，把引用来源一起放入 prompt。
5. **引用与拒答**：答案必须能指向来源；资料不足时说不知道，不编造。
6. **知识更新**：处理新增、修改、删除、版本回滚和权限同步。
7. **RAG 评估**：分别评估检索层 recall/precision 和生成层 groundedness/faithfulness。

对应练习路径：

```bash
python examples/05_rag_agent/main.py          # 无 API Key，本地检索
python examples/09_rag_with_embeddings/main.py
python examples/17_chromadb_rag/main.py       # 可选外部服务/持久化向量库
```

评分 Rubric：

| 维度 | 通过标准 | 进阶标准 |
|------|----------|----------|
| 检索 | 10 个问题中多数能找回正确 chunk | 能解释 miss 的原因并调整 chunk/top_k |
| 生成 | 答案只基于检索片段 | 答案带清晰引用并能处理冲突资料 |
| 安全 | 不执行文档中的恶意指令 | 有 Prompt Injection 测试样例 |
| 更新 | 知道如何重建索引 | 能设计增量更新和删除策略 |

## 文件位置

```text
examples/05_rag_agent/main.py
```

## 基本流程

```text
文档 -> 切分 -> 向量化 -> 存储
问题 -> 向量化 -> 检索相关片段 -> 生成回答
```

示例中为了减少依赖，使用简单关键词检索。真实生产系统通常会使用 embedding 和 vector database。

## 文档切分

切分太大，检索不准；切分太小，上下文不完整。常见做法是：

- 每段 300 到 1000 个 token。
- 段落之间保留 overlap。
- 保留标题、来源、页码等 metadata。

## 检索

检索可以组合多种方式：

- 关键词检索。
- embedding 相似度检索。
- metadata 过滤。
- rerank。

不要迷信单一 embedding。很多业务场景中，关键词过滤和 metadata 过滤非常重要。

## 生成回答

生成时要把检索片段明确放进上下文，并要求模型基于片段回答。如果资料不足，应该允许模型说不知道。

推荐原则：

- 引用来源。
- 不编造文档中没有的内容。
- 区分事实和推测。
- 对冲突资料给出说明。

## RAG 常见问题

### 检索不到

可能是切分不好、query 改写不好、metadata 过滤太严格。

### 检索到了但回答错

可能是 prompt 没有限制、上下文太多、片段互相冲突。

### 成本太高

可能是召回片段太多、chunk 太大、没有缓存。

## 文档摄取流程

生产 RAG 通常分为离线摄取和在线问答。

离线摄取：

```text
原始文档 -> 清洗 -> 切分 -> embedding -> 建索引 -> 记录元数据
```

在线问答：

```text
用户问题 -> 查询改写 -> 检索 -> 重排 -> 组装上下文 -> 生成答案 -> 返回引用
```

把这两个流程分开，可以避免用户请求时重复处理文档，也方便更新和回滚索引。

## Chunk 设计

切分文档时要考虑：

- 每个 chunk 应表达一个相对完整的语义单元。
- chunk 太小会丢上下文。
- chunk 太大会降低召回精度。
- 标题、章节、表格说明要尽量保留。
- 每个 chunk 要带来源、章节、更新时间和权限标签。

常见做法是按标题和段落切分，再设置少量 overlap。不要盲目按固定字符数切分所有文档。

## 检索与重排

基础向量检索只解决“语义相似”，不保证最有用。可以加入：

- 关键词过滤：产品名、版本号、地区、时间。
- 权限过滤：只检索用户有权看的文档。
- 时间过滤：优先新文档。
- rerank：对候选片段重新排序。
- query rewrite：把口语问题改写成更适合检索的查询。

## 引用与可信度

RAG 答案最好带引用。引用不是装饰，它能帮助用户判断答案依据，也方便调试。

建议返回：

- 文档标题。
- 章节或页面。
- 更新时间。
- 片段摘要。
- 链接或内部文档 ID。

如果检索结果不足，Agent 应该说明“没有找到足够依据”，而不是编造答案。

## 知识更新

企业知识会变化。你需要设计：

- 增量更新。
- 删除和撤回。
- 文档版本。
- 索引重建。
- 过期文档过滤。
- 权限变更同步。

如果文档被删除但向量库仍能检索出来，就会产生严重风险。

## RAG 评估指标

至少评估两层：

检索层：

- 相关片段是否被召回。
- 排名前几条是否足够好。
- 是否召回无权限文档。

生成层：

- 答案是否基于检索内容。
- 是否正确引用来源。
- 不知道时是否拒答。
- 是否被文档中的恶意指令影响。

RAG 的问题常常不是模型不会回答，而是检索给了错误上下文。

## 完整 RAG Pipeline 代码

下面的代码实现了一个最小但完整的 RAG 流程：文档摄入 → 向量化 → 检索 → 生成回答。使用 DeepSeek API 做生成，用简单的 TF-IDF 模拟向量检索（以免引入额外依赖）。

```python
"""rag_pipeline.py —— 从文档到答案的完整 RAG 流程"""
import json, os, math, re
from collections import Counter
from openai import OpenAI

# ========== 1. 文档切分 ==========
def split_document(text: str, chunk_size: int = 500, overlap: int = 100) -> list[dict]:
    """按段落切分文档，保留 overlap 和 metadata"""
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', text) if len(p.strip()) > 20]
    chunks = []
    for i, para in enumerate(paragraphs):
        # 如果段落很长，再按句子切
        if len(para) > chunk_size:
            sentences = re.split(r'(?<=[。！？.!?])\s*', para)
            current = ""
            for sent in sentences:
                if len(current) + len(sent) > chunk_size and current:
                    chunks.append({"id": len(chunks), "text": current.strip(), "source_index": i})
                    current = sent[-overlap:] + sent if overlap else sent
                else:
                    current += sent
            if current.strip():
                chunks.append({"id": len(chunks), "text": current.strip(), "source_index": i})
        else:
            chunks.append({"id": len(chunks), "text": para, "source_index": i})
    return chunks

# ========== 2. 简单 TF-IDF 向量化（生产环境换 embedding） ==========
class SimpleVectorStore:
    def __init__(self):
        self.chunks: list[dict] = []
        self.idf: dict[str, float] = {}

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', text.lower())

    def _compute_idf(self):
        N = len(self.chunks)
        df = Counter()
        for chunk in self.chunks:
            for token in set(self._tokenize(chunk["text"])):
                df[token] += 1
        self.idf = {t: math.log((N + 1) / (df[t] + 1)) + 1 for t in df}

    def add_chunks(self, chunks: list[dict]):
        self.chunks.extend(chunks)
        self._compute_idf()

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        query_tokens = self._tokenize(query)
        query_tf = Counter(query_tokens)
        scores = []
        for chunk in self.chunks:
            chunk_tokens = self._tokenize(chunk["text"])
            chunk_tf = Counter(chunk_tokens)
            # TF-IDF 余弦相似度
            dot = sum(query_tf[t] * self.idf.get(t, 0) * chunk_tf[t] * self.idf.get(t, 0)
                     for t in set(query_tokens) & set(chunk_tokens))
            norm_q = math.sqrt(sum((query_tf[t] * self.idf.get(t, 0)) ** 2 for t in query_tokens))
            norm_c = math.sqrt(sum((chunk_tf[t] * self.idf.get(t, 0)) ** 2 for t in chunk_tokens))
            score = dot / (norm_q * norm_c) if norm_q and norm_c else 0
            if score > 0:
                scores.append((score, chunk))
        scores.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scores[:top_k]]

# ========== 3. 上下文组装 ==========
def build_prompt(query: str, retrieved_chunks: list[dict]) -> str:
    context = "\n\n---\n\n".join(
        f"[来源 {c['id']}] {c['text']}" for c in retrieved_chunks
    )
    return f"""你是一个基于知识库的问答助手。请只根据以下资料回答问题。
如果资料不足以回答，请明确说"当前资料无法回答该问题"。

资料：
{context}

问题：{query}

回答要求：
- 引用资料中的具体内容
- 标注引用来源（如 [来源 0]）
- 不编造资料中没有的信息"""

# ========== 4. 完整 Pipeline ==========
def rag_pipeline(document_text: str, query: str, top_k: int = 3) -> str:
    # 摄入阶段
    chunks = split_document(document_text)
    print(f"[摄入] 文档已切分成 {len(chunks)} 个 chunk")

    store = SimpleVectorStore()
    store.add_chunks(chunks)
    print(f"[索引] 已建立 {len(store.idf)} 个词的 IDF 索引")

    # 检索阶段
    retrieved = store.search(query, top_k=top_k)
    print(f"[检索] 找回 {len(retrieved)} 个相关片段:")
    for c in retrieved:
        print(f"  - [{c['id']}] {c['text'][:80]}...")

    if not retrieved:
        return "未找到相关文档片段，无法回答。"

    # 生成阶段
    client = OpenAI(
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        api_key=os.getenv("DEEPSEEK_API_KEY"),
    )
    prompt = build_prompt(query, retrieved)
    response = client.chat.completions.create(
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
    )
    return response.choices[0].message.content

# ========== 5. 测试 ==========
if __name__ == "__main__":
    doc = """
AI Agent 是一个能围绕目标自主执行步骤的软件系统。
它通常由模型、工具、状态、记忆、任务控制和安全策略组成。

工具是 Agent 接触外部世界的方式。工具设计得好 Agent 会稳定很多。
工具设计得差，模型再强也容易出错。好工具应该名字清晰、参数少、返回结构稳定。

RAG 是 Retrieval-Augmented Generation，意思是检索增强生成。
它的流程是：用户问题 -> 检索相关文档 -> 把文档片段放入上下文 -> 模型回答。
RAG 适合回答企业文档、产品手册、内部知识库等问题。
"""
    answer = rag_pipeline(doc, "RAG 是什么，适合什么场景")
    print(f"\n[RAG 回答]\n{answer}")
```

## RAG 调试技巧

RAG 系统出问题时，不要直接调 prompt。按下面顺序排查，每个环节都有对应的诊断方法。

### 1. 检查检索是否召回正确片段

```python
def diagnose_retrieval(query: str, store: SimpleVectorStore, golden_chunks: list[int]):
    """诊断：检索结果是否包含预期片段"""
    results = store.search(query, top_k=5)
    result_ids = {c["id"] for c in results}
    golden_set = set(golden_chunks)

    recall = len(result_ids & golden_set) / len(golden_set) if golden_set else 0
    print(f"召回率: {recall:.2%}")
    print(f"找回的 chunk ID: {result_ids}")
    print(f"期望的 chunk ID: {golden_set}")

    for c in results:
        print(f"  [{c['id']}] score 下取 {c['text'][:100]}...")
    return recall
```

### 2. 检查切分是否破坏了语义

常见症状：正确答案在原文中，但切分后信息断裂。

```python
def diagnose_chunks(chunks: list[dict], query: str):
    """诊断：查看每个 chunk 是否包含查询关键词"""
    keywords = re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', query.lower())
    for c in chunks:
        hit = [kw for kw in keywords if kw in c["text"].lower()]
        marker = "✓ 命中" if hit else "✗ 缺失"
        print(f"[{c['id']}] {marker}: {hit} | {c['text'][:80]}...")
```

### 3. 检查 prompt 是否约束了模型

```python
def diagnose_prompt(prompt: str):
    """诊断：打印完整 prompt 并检查关键元素"""
    print(f"Prompt 长度: {len(prompt)} 字符")
    print(f"包含'只根据以下资料': {'只根据以下资料' in prompt}")
    print(f"包含'不要编造': {'不要编造' in prompt or '不编造' in prompt}")
    # 查看上下文占比
    context_start = prompt.find("资料：")
    user_start = prompt.find("问题：")
    print(f"上下文长度: {user_start - context_start} 字符左右")
```

### 4. 常见问题速查

| 现象 | 可能原因 | 排查方法 |
|------|---------|---------|
| 答案和问题不相关 | chunk 没召回 | 打印检索结果，看 chunk ID |
| 答案漏了关键信息 | chunk 太大或太小 | 调整 chunk_size，跑 diagnose_chunks |
| 模型编造内容 | prompt 约束不够 | 检查 prompt 是否含"只根据资料" |
| 检索到无关内容 | IDF 词表或阈值问题 | 降低 top_k 或提高相似度阈值 |
| 多轮对话时重复答案 | 没带上历史记忆 | 检查 messages 是否包含历史 |
| 答案很慢 | chunk 太多或太大 | 减少 top_k，减小 chunk_size |

### 5. 最小调试流程

遇到 RAG 问题，按这个顺序过一遍：

```text
1. 打印 query → 确认用户问题传对了
2. 打印 retrieved chunks + scores → 确认检索质量
3. 打印完整 prompt → 确认上下文组装正确
4. 打印模型 raw response → 确认是检索问题还是生成问题
5. 用 golden chunks 跑 diagnose_retrieval → 量化检索质量
```
