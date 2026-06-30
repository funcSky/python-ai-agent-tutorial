from __future__ import annotations

import json
import os
from typing import Any

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ── DeepSeek 配置 ──────────────────────────────────────────────────
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ── ChromaDB 持久化存储 ────────────────────────────────────────────
CHROMA_PATH = os.path.join(os.path.dirname(__file__), "chroma_data")
chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)

# 使用 sentence-transformers 作为 embedding 函数
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="paraphrase-multilingual-MiniLM-L12-v2",
)

# 获取或创建集合
collection = chroma_client.get_or_create_collection(
    name="product_policies",
    embedding_function=embedding_fn,
    metadata={"description": "商品政策文档向量库"},
)


# ── 10 条中文商品政策文档 ──────────────────────────────────────────
POLICIES: list[dict[str, Any]] = [
    {
        "id": "P01", "title": "7天无理由退货",
        "content": "自签收之日起7天内，未拆封、未使用的商品支持无理由退货。退回运费由买家承担。退货商品须保持原包装完整，赠品需一并退回。",
        "category": "退换货", "tags": "退货,无理由,7天",
    },
    {
        "id": "P02", "title": "15天质量问题换货",
        "content": "签收后15天内如发现商品存在非人为质量问题，可申请换货。换货产生的运费由卖家承担。需提供质量问题照片作为凭证。",
        "category": "退换货", "tags": "换货,质量问题,15天",
    },
    {
        "id": "P03", "title": "电子产品保修政策",
        "content": "手机、电脑、平板等电子产品享有一年免费保修服务。保修期内非人为损坏免费维修。人为损坏或自行拆机不在保修范围内。",
        "category": "保修", "tags": "保修,电子产品,一年",
    },
    {
        "id": "P04", "title": "发票申请流程",
        "content": "订单完成后7个工作日内可在个人中心申请电子发票。发票类型支持个人和增值税专用发票。电子发票与纸质发票具有同等法律效力。",
        "category": "发票", "tags": "发票,电子发票,增值税",
    },
    {
        "id": "P05", "title": "物流配送时效",
        "content": "全国大部分地区下单后48小时内发货。一线城市支持当日达。偏远地区配送时效可能延长至3-5个工作日。发货后提供物流单号实时追踪。",
        "category": "物流", "tags": "物流,发货,时效,追踪",
    },
    {
        "id": "P06", "title": "优惠券使用规则",
        "content": "优惠券有效期以券面标注为准，过期作废。每笔订单限用一张优惠券，不可与其他促销活动叠加。优惠券不可提现、不可转让。",
        "category": "优惠", "tags": "优惠券,促销,叠加",
    },
    {
        "id": "P07", "title": "会员积分规则",
        "content": "每消费1元积1分，积分有效期为一年。积分可在下单时抵扣现金，100积分=1元。生日当月消费享双倍积分。积分不可转让。",
        "category": "会员", "tags": "积分,会员,抵扣",
    },
    {
        "id": "P08", "title": "商品价格保护",
        "content": "购买后7天内如商品降价，可申请退还差价。差价以实际支付金额和降价后标价的差额为准。限时秒杀、拼团等特殊活动不参与价格保护。",
        "category": "价格", "tags": "价格保护,降价,差价",
    },
    {
        "id": "P09", "title": "跨境商品说明",
        "content": "跨境商品从保税仓发货，清关时效约3-5个工作日。跨境商品不支持7天无理由退货，如有质量问题可联系客服处理。需提供身份证信息用于清关。",
        "category": "跨境", "tags": "跨境,保税仓,清关",
    },
    {
        "id": "P10", "title": "大件商品配送",
        "content": "大家电、家具等大件商品提供送货上门和安装服务。配送前客服会电话确认收货地址和时间。安装服务需提前预约，安装费用根据商品类型收取。",
        "category": "物流", "tags": "大件,配送,安装,预约",
    },
]


# ── 文档索引 ──────────────────────────────────────────────────────
def index_documents(docs: list[dict[str, Any]] | None = None) -> int:
    """将所有政策文档写入 ChromaDB。如果集合已有数据则先清空。"""
    if docs is None:
        docs = POLICIES

    existing = collection.count()
    if existing > 0:
        print(f"[重置] 清空现有 {existing} 条文档...")
        # 获取所有已有 ids 并删除
        all_ids = collection.get()["ids"]
        if all_ids:
            collection.delete(ids=all_ids)

    collection.add(
        documents=[f"【{d['title']}】{d['content']}" for d in docs],
        metadatas=[
            {
                "doc_id": d["id"],
                "title": d["title"],
                "category": d["category"],
                "tags": d["tags"],
                "source": f"政策文档 {d['id']}",
            }
            for d in docs
        ],
        ids=[d["id"] for d in docs],
    )
    print(f"[索引完成] 共 {len(docs)} 条文档")
    return len(docs)


# ── 添加单条文档 ──────────────────────────────────────────────────
def add_document(doc_id: str, title: str, content: str, category: str = "", tags: str = "") -> dict[str, Any]:
    """向向量库添加一条新文档。"""
    try:
        collection.add(
            documents=[f"【{title}】{content}"],
            metadatas=[{
                "doc_id": doc_id, "title": title,
                "category": category, "tags": tags,
                "source": f"政策文档 {doc_id}",
            }],
            ids=[doc_id],
        )
        return {"ok": True, "data": {"id": doc_id, "title": title}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": str(e)}


# ── 删除文档 ──────────────────────────────────────────────────────
def delete_document(doc_id: str) -> dict[str, Any]:
    """从向量库删除指定文档。"""
    try:
        collection.delete(ids=[doc_id])
        return {"ok": True, "data": {"deleted": doc_id}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": str(e)}


# ── 检索 ──────────────────────────────────────────────────────────
def search_policies(
    query: str,
    top_k: int = 3,
    category_filter: str | None = None,
) -> list[dict[str, Any]]:
    """向量检索 + 可选的 metadata 过滤。返回带相似度分数的结果列表。"""
    where_filter = None
    if category_filter:
        where_filter = {"category": category_filter}

    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where=where_filter,
    )

    output: list[dict[str, Any]] = []
    if not results["ids"] or not results["ids"][0]:
        return output

    for i, doc_id in enumerate(results["ids"][0]):
        distance = results["distances"][0][i]
        similarity = 1.0 - distance  # ChromaDB 使用 cosine distance
        output.append({
            "id": doc_id,
            "document": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "similarity": round(similarity, 4),
        })
    return output


# ── RAG 问答 ──────────────────────────────────────────────────────
def rag_qa(query: str, top_k: int = 3) -> dict[str, Any]:
    """检索 + DeepSeek 生成回答，返回答案和引用来源。"""
    results = search_policies(query, top_k=top_k)

    if not results:
        return {
            "ok": True,
            "data": {"answer": "抱歉，没有找到相关政策信息。建议联系人工客服获取帮助。", "sources": []},
            "error": None,
        }

    # 构建带来源引用的上下文
    context_parts: list[str] = []
    sources: list[dict[str, str]] = []
    for r in results:
        meta = r["metadata"]
        context_parts.append(f"[来源: {meta['title']}]\n{r['document']}")
        sources.append({
            "title": meta["title"],
            "doc_id": meta.get("doc_id", ""),
            "similarity": str(r["similarity"]),
        })

    context = "\n\n---\n\n".join(context_parts)

    # LLM 生成
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是一个中文电商客服助手。根据以下政策文档回答用户问题。"
                    "如果政策文档不包含答案，请如实告知并建议联系人工客服。"
                    "回答要简洁、准确，必须在末尾注明引用来源的政策名称。"
                ),
            },
            {
                "role": "user",
                "content": f"参考政策文档：\n{context}\n\n用户问题：{query}",
            },
        ],
        temperature=0.3,
    )

    answer = response.choices[0].message.content or ""
    return {
        "ok": True,
        "data": {"answer": answer, "sources": sources},
        "error": None,
    }


# ── 主流程 ────────────────────────────────────────────────────────
def main() -> None:
    print("=== ChromaDB RAG 示例 ===\n")

    # 1. 索引文档
    print("[1] 索引政策文档...")
    index_documents(POLICIES)
    print(f"    集合文档数: {collection.count()}\n")

    # 2. 展示添加文档
    print("[2] 添加一条新文档...")
    result = add_document(
        doc_id="P11",
        title="会员等级权益",
        content="VIP会员享9折优惠，白金会员享8.5折，钻石会员享8折。各级会员每年消费满额自动升级。",
        category="会员",
        tags="会员等级,VIP,折扣",
    )
    print(f"    结果: {json.dumps(result, ensure_ascii=False)}")
    print(f"    集合文档数: {collection.count()}\n")

    # 3. 基础检索
    print("[3] 基础语义检索「手机坏了」...")
    results = search_policies("手机坏了", top_k=3)
    for r in results:
        print(f"    [{r['id']}] {r['metadata']['title']} (相似度 {r['similarity']})")

    # 4. 按 metadata 过滤检索
    print("\n[4] 按 category='物流' 过滤检索「发货时间」...")
    results = search_policies("发货时间", top_k=3, category_filter="物流")
    for r in results:
        print(f"    [{r['id']}] {r['metadata']['title']} (相似度 {r['similarity']})")

    # 5. 删除文档
    print("\n[5] 删除文档 P11...")
    result = delete_document("P11")
    print(f"    结果: {json.dumps(result, ensure_ascii=False)}")
    print(f"    集合文档数: {collection.count()}\n")

    # 6. RAG 问答
    print("[6] RAG 问答测试...")
    test_queries = [
        "买了手机用了半年坏了怎么办？",
        "退货要自己出运费吗？",
        "跨境商品可以退货吗？",
        "怎么申请开发票？",
    ]
    for q in test_queries:
        print(f"\n    用户: {q}")
        result = rag_qa(q)
        data = result["data"]
        print(f"    客服: {data['answer'][:120]}...")
        if data["sources"]:
            src_titles = [s["title"] for s in data["sources"]]
            print(f"    引用来源: {', '.join(src_titles)}")

    print("\n" + "=" * 60)
    print("ChromaDB 持久化路径:", CHROMA_PATH)
    print("输入自定义问题（输入 exit 退出）：")
    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            result = rag_qa(user_input)
            data = result["data"]
            print(f"\n客服: {data['answer']}")
            if data["sources"]:
                print("引用来源:")
                for s in data["sources"]:
                    print(f"  - {s['title']} (相似度: {s['similarity']})")
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    main()
