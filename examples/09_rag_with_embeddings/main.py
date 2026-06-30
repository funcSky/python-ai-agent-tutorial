from __future__ import annotations

import json
import os
from typing import Any

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from sentence_transformers import SentenceTransformer

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ── 10 条中文商品政策文档 ───────────────────────────────────────
POLICIES: list[dict[str, str]] = [
    {"id": "P01", "title": "7天无理由退货", "content": "自签收之日起7天内，未拆封、未使用的商品支持无理由退货。退回运费由买家承担。退货商品须保持原包装完整，赠品需一并退回。"},
    {"id": "P02", "title": "15天质量问题换货", "content": "签收后15天内如发现商品存在非人为质量问题，可申请换货。换货产生的运费由卖家承担。需提供质量问题照片作为凭证。"},
    {"id": "P03", "title": "电子产品保修政策", "content": "手机、电脑、平板等电子产品享有一年免费保修服务。保修期内非人为损坏免费维修。人为损坏或自行拆机不在保修范围内。"},
    {"id": "P04", "title": "发票申请流程", "content": "订单完成后7个工作日内可在个人中心申请电子发票。发票类型支持个人和增值税专用发票。电子发票与纸质发票具有同等法律效力。"},
    {"id": "P05", "title": "物流配送时效", "content": "全国大部分地区下单后48小时内发货。一线城市支持当日达。偏远地区配送时效可能延长至3-5个工作日。发货后提供物流单号实时追踪。"},
    {"id": "P06", "title": "优惠券使用规则", "content": "优惠券有效期以券面标注为准，过期作废。每笔订单限用一张优惠券，不可与其他促销活动叠加。优惠券不可提现、不可转让。"},
    {"id": "P07", "title": "会员积分规则", "content": "每消费1元积1分，积分有效期为一年。积分可在下单时抵扣现金，100积分=1元。生日当月消费享双倍积分。积分不可转让。"},
    {"id": "P08", "title": "商品价格保护", "content": "购买后7天内如商品降价，可申请退还差价。差价以实际支付金额和降价后标价的差额为准。限时秒杀、拼团等特殊活动不参与价格保护。"},
    {"id": "P09", "title": "跨境商品说明", "content": "跨境商品从保税仓发货，清关时效约3-5个工作日。跨境商品不支持7天无理由退货，如有质量问题可联系客服处理。需提供身份证信息用于清关。"},
    {"id": "P10", "title": "大件商品配送", "content": "大家电、家具等大件商品提供送货上门和安装服务。配送前客服会电话确认收货地址和时间。安装服务需提前预约，安装费用根据商品类型收取。"},
]


# ── Embedding 与向量检索 ────────────────────────────────────────
class VectorStore:
    """基于 NumPy 的轻量级向量存储和检索。"""

    def __init__(self, model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
        print(f"[加载 embedding 模型] {model_name}")
        self.encoder = SentenceTransformer(model_name)
        self.documents: list[dict[str, str]] = []
        self.embeddings: np.ndarray | None = None

    def add_documents(self, docs: list[dict[str, str]]) -> None:
        """计算 embedding 并存储。"""
        self.documents = docs
        texts = [f"{d['title']}：{d['content']}" for d in docs]
        self.embeddings = self.encoder.encode(texts, normalize_embeddings=True)
        print(f"[已索引] {len(docs)} 条文档，向量维度 {self.embeddings.shape[1]}")

    def search(self, query: str, top_k: int = 3) -> list[tuple[dict[str, str], float]]:
        """余弦相似度检索 top_k 条最相关文档。"""
        if self.embeddings is None:
            return []
        query_vec = self.encoder.encode([query], normalize_embeddings=True)
        scores = np.dot(self.embeddings, query_vec.T).flatten()  # cosine similarity
        top_indices = np.argsort(scores)[::-1][:top_k]
        results: list[tuple[dict[str, str], float]] = []
        for idx in top_indices:
            if scores[idx] > 0.3:  # 相关性阈值
                results.append((self.documents[idx], float(scores[idx])))
        return results


# ── RAG 问答流程 ────────────────────────────────────────────────
def rag_qa(store: VectorStore, query: str, top_k: int = 3) -> str:
    """检索 + LLM 生成完整流程。"""
    # 步骤 1：向量检索
    results = store.search(query, top_k=top_k)
    if not results:
        return "抱歉，没有找到相关政策信息。建议联系人工客服获取帮助。"

    # 步骤 2：构建上下文
    print(f"\n[检索到 {len(results)} 条相关文档]")
    context_parts: list[str] = []
    for doc, score in results:
        print(f"  [{doc['id']}] {doc['title']} (相关度 {score:.3f})")
        context_parts.append(f"### {doc['title']}\n{doc['content']}")
    context = "\n\n".join(context_parts)

    # 步骤 3：LLM 生成回答
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "你是一个中文电商客服助手。根据以下政策文档回答用户问题。"
                "如果政策文档不包含答案，请如实告知并建议联系人工客服。"
                "回答要简洁、准确，引用具体政策名称。"
            ),
        },
        {
            "role": "user",
            "content": f"参考政策：\n{context}\n\n用户问题：{query}",
        },
    ]
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.3,
    )
    return response.choices[0].message.content or ""


def main() -> None:
    print("=== RAG with Embeddings ===\n")

    # 初始化向量库并索引文档
    store = VectorStore()
    store.add_documents(POLICIES)

    # 内置测试
    test_queries = [
        "买了手机用了半年坏了怎么办？",
        "退货要自己出运费吗？",
        "用什么快递发货？几天能到？",
        "怎么申请开发票？",
        "积分能不能转给别人？",
    ]
    print("\n" + "=" * 60)
    for i, q in enumerate(test_queries, 1):
        print(f"\n--- 测试 {i} ---")
        print(f"用户：{q}")
        answer = rag_qa(store, q)
        print(f"\n客服：{answer}")
        print("-" * 40)

    # 交互模式
    print("\n" + "=" * 60)
    print("输入自定义问题（输入 exit 退出）：")
    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            answer = rag_qa(store, user_input)
            print(f"\n客服：{answer}")
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    main()
