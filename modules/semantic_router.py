#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
海狸系统语义补强 - 语义路由器
从"关键词匹配"到"语义意图路由"

Author: 海狸 🦫
Date: 2026-04-03
"""

import os
import json
import sqlite3
import requests
from pathlib import Path
from typing import Dict, Tuple, List
from dataclasses import dataclass

# 配置
OLLAMA_URL = "http://localhost:11434/api/embeddings"
MODEL = "nomic-embed-text"
VEC_DB_PATH = Path("/home/admin/.openclaw/workspace/data/semantic_kb.db")

@dataclass
class IntentResult:
    """意图识别结果"""
    intent_id: str
    intent_name: str
    similarity: float
    confidence: str  # high/medium/low

class SemanticRouter:
    """语义路由器"""
    
    def __init__(self):
        self.db_path = str(VEC_DB_PATH)
    
    def _get_embedding(self, text: str) -> list:
        """获取文本向量"""
        try:
            response = requests.post(OLLAMA_URL, json={
                "model": MODEL,
                "prompt": text
            }, timeout=30)
            
            if response.status_code == 200:
                return response.json().get("embedding", [])
        except Exception as e:
            print(f"[SemanticRouter] 错误: {e}")
        return []
    
    def _cosine_similarity(self, vec1: list, vec2: list) -> float:
        """计算余弦相似度"""
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0
        
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a * a for a in vec1) ** 0.5
        norm2 = sum(b * b for b in vec2) ** 0.5
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    def route_intent(self, user_input: str) -> IntentResult:
        """语义意图路由"""
        input_embedding = self._get_embedding(user_input)
        
        if not input_embedding:
            return IntentResult("intent_quote", "报价/工艺", 0.0, "low")
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, embedding_json FROM intent_centers")
        centers = cursor.fetchall()
        conn.close()
        
        max_similarity = 0.0
        best_intent = None
        
        for center_id, center_name, embedding_json in centers:
            center_embedding = json.loads(embedding_json)
            similarity = self._cosine_similarity(input_embedding, center_embedding)
            
            if similarity > max_similarity:
                max_similarity = similarity
                best_intent = (center_id, center_name)
        
        if max_similarity >= 0.85:
            confidence = "high"
        elif max_similarity >= 0.70:
            confidence = "medium"
        else:
            confidence = "low"
        
        return IntentResult(
            intent_id=best_intent[0] if best_intent else "intent_quote",
            intent_name=best_intent[1] if best_intent else "报价/工艺",
            similarity=max_similarity,
            confidence=confidence
        )
    
    def semantic_dedup(self, user_input: str, history: List[str], threshold: float = 0.92) -> Tuple[bool, float, str]:
        """语义防抖：检测重复意图"""
        if not history:
            return False, 0.0, ""
        
        current_embedding = self._get_embedding(user_input)
        if not current_embedding:
            return False, 0.0, ""
        
        for hist_input in history[-5:]:
            hist_embedding = self._get_embedding(hist_input)
            if hist_embedding:
                similarity = self._cosine_similarity(current_embedding, hist_embedding)
                if similarity >= threshold:
                    return True, similarity, hist_input
        
        return False, 0.0, ""
    
    def search_knowledge(self, query: str, top_k: int = 3) -> List[Dict]:
        """语义检索知识库"""
        query_embedding = self._get_embedding(query)
        if not query_embedding:
            return []
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, category, content, embedding_json FROM knowledge")
        knowledge = cursor.fetchall()
        conn.close()
        
        results = []
        for kid, category, content, embedding_json in knowledge:
            kb_embedding = json.loads(embedding_json)
            similarity = self._cosine_similarity(query_embedding, kb_embedding)
            results.append({
                "id": kid,
                "category": category,
                "content": content[:500],
                "similarity": similarity
            })
        
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    def deep_search(self, query: str, min_similarity: float = 0.7) -> Dict:
        """
        深度语义检索模式（专家评审修复）
        
        Args:
            query: 查询文本
            min_similarity: 最小相似度阈值
        
        Returns:
            深度检索结果，包含量化数据和决策支持
        """
        # 1. 标准向量检索
        base_results = self.search_knowledge(query, top_k=5)
        
        # 2. 过滤低相似度结果
        filtered = [r for r in base_results if r["similarity"] >= min_similarity]
        
        # 3. 提取量化数据
        quantitative_data = []
        for result in filtered:
            content = result["content"]
            # 提取数字、百分比、成本系数等
            import re
            numbers = re.findall(r'[\d.]+(?:mm|%|元|倍|道)', content)
            percentages = re.findall(r'[\d.]+%', content)
            costs = re.findall(r'[+-][\d.]+%', content)
            
            quantitative_data.append({
                "id": result["id"],
                "category": result["category"],
                "similarity": result["similarity"],
                "numbers": numbers,
                "percentages": percentages,
                "costs": costs,
                "content": content
            })
        
        # 4. 生成决策支持
        decision_support = {
            "high_confidence": len([r for r in filtered if r["similarity"] >= 0.85]),
            "medium_confidence": len([r for r in filtered if 0.7 <= r["similarity"] < 0.85]),
            "quantitative_items": sum(len(d["numbers"]) for d in quantitative_data),
            "best_match": filtered[0] if filtered else None
        }
        
        return {
            "query": query,
            "results": filtered,
            "quantitative_data": quantitative_data,
            "decision_support": decision_support,
            "search_depth": "deep",
            "timestamp": datetime.now().isoformat()
        }

if __name__ == "__main__":
    print("=" * 60)
    print("🦫 语义路由器测试")
    print("=" * 60)
    
    router = SemanticRouter()
    
    test_inputs = [
        "这个轴承套帮我报个价，AL6061，100件",
        "什么是硬质阳极氧化？",
        "重启系统",
        "帮我算算6061铝件的价格",
        "我想知道6061这种材料加工需要多少钱？"
    ]
    
    print("\n=== 意图路由测试 ===")
    for inp in test_inputs:
        result = router.route_intent(inp)
        print(f"\n输入: {inp}")
        print(f"意图: {result.intent_name}")
        print(f"相似度: {result.similarity:.3f}")
        print(f"置信度: {result.confidence}")
    
    print("\n=== 语义防抖测试 ===")
    history = ["帮我报价这个6061铝件", "这个零件多少钱"]
    
    test_cases = [
        "帮我算算6061铝件的价格",
        "我想知道6061这种材料加工需要多少钱？",
        "什么是硬质阳极氧化？"
    ]
    
    for inp in test_cases:
        is_dup, sim, matched = router.semantic_dedup(inp, history)
        print(f"\n输入: {inp}")
        if is_dup:
            print(f"✅ 语义命中 | 相似度: {sim:.3f}")
            print(f"匹配: {matched}")
        else:
            print(f"❌ 新意图，需要处理")