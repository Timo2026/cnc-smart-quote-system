#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
海狸系统语义补强 - 向量化预处理 (轻量版)
使用SQLite + JSON存储向量

Author: 海狸 🦫
Date: 2026-04-03
"""

import os
import json
import sqlite3
import requests
from pathlib import Path
from datetime import datetime

# 配置
OLLAMA_URL = "http://localhost:11434/api/embeddings"
MODEL = "nomic-embed-text"
KB_PATH = Path("/home/admin/.openclaw/workspace/kb")
DATA_PATH = Path("/home/admin/.openclaw/workspace/data")
VEC_DB_PATH = DATA_PATH / "semantic_kb.db"

def get_embedding(text: str) -> list:
    """获取文本的向量嵌入"""
    try:
        print(f"  调用Ollama: {text[:30]}...")
        response = requests.post(OLLAMA_URL, json={
            "model": MODEL,
            "prompt": text
        }, timeout=30)
        
        if response.status_code == 200:
            return response.json().get("embedding", [])
        else:
            print(f"  ❌ 嵌入失败: HTTP {response.status_code}")
            return []
    except Exception as e:
        print(f"  ❌ 错误: {e}")
        return []

def init_db():
    """初始化数据库"""
    DATA_PATH.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(str(VEC_DB_PATH))
    cursor = conn.cursor()
    
    # 创建知识表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS knowledge (
            id TEXT PRIMARY KEY,
            category TEXT,
            content TEXT,
            embedding_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建意图中心表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS intent_centers (
            id TEXT PRIMARY KEY,
            name TEXT,
            description TEXT,
            embedding_json TEXT
        )
    """)
    
    conn.commit()
    return conn

def load_knowledge_files():
    """加载知识库文件"""
    knowledge = []
    
    # 加载材料数据库
    material_path = KB_PATH / "材料数据库"
    if material_path.exists():
        for f in material_path.glob("*.md"):
            with open(f, 'r', encoding='utf-8') as file:
                content = file.read()
                knowledge.append({
                    "id": f"material_{f.stem}",
                    "category": "材料数据库",
                    "content": content
                })
    
    # 加载工艺知识库
    process_path = KB_PATH / "工艺知识库"
    if process_path.exists():
        for f in process_path.glob("*.md"):
            with open(f, 'r', encoding='utf-8') as file:
                content = file.read()
                knowledge.append({
                    "id": f"process_{f.stem}",
                    "category": "工艺知识库",
                    "content": content
                })
    
    # 加载技术知识
    tech_path = KB_PATH / "技术知识"
    if tech_path.exists():
        for f in tech_path.glob("*.md"):
            with open(f, 'r', encoding='utf-8') as file:
                content = file.read()
                knowledge.append({
                    "id": f"tech_{f.stem}",
                    "category": "技术知识",
                    "content": content[:2000]
                })
    
    return knowledge

def init_intent_centers(conn):
    """初始化意图聚类中心"""
    cursor = conn.cursor()
    
    # 三个意图中心
    centers = [
        {
            "id": "intent_quote",
            "name": "报价/工艺",
            "description": "包含材质、公差、加工数量等报价相关内容",
            "samples": [
                "帮我报价",
                "这个零件多少钱",
                "AL6061加工费用",
                "铝合金6061报价",
                "CNC加工价格",
                "这个轴承套帮我报个价"
            ]
        },
        {
            "id": "intent_query",
            "name": "知识查询",
            "description": "关于刀具、数字孪生、表面处理等技术知识",
            "samples": [
                "什么是硬质阳极氧化",
                "刀具磨损怎么办",
                "数字孪生技术",
                "表面处理工艺",
                "H7公差是什么"
            ]
        },
        {
            "id": "intent_control",
            "name": "系统控制",
            "description": "备份、重启、状态查询等系统操作",
            "samples": [
                "重启系统",
                "查看状态",
                "备份报价数据",
                "系统健康检查"
            ]
        }
    ]
    
    print("\n初始化意图聚类中心...")
    
    for center in centers:
        print(f"\n中心 [{center['name']}]:")
        
        # 合并样本
        combined_text = center['description'] + " " + " ".join(center['samples'])
        
        # 获取向量
        embedding = get_embedding(combined_text)
        
        if embedding:
            cursor.execute(
                "INSERT OR REPLACE INTO intent_centers VALUES (?, ?, ?, ?)",
                (center['id'], center['name'], center['description'], json.dumps(embedding))
            )
            print(f"  ✅ 已向量化")
        else:
            print(f"  ❌ 向量化失败")
    
    conn.commit()

def vectorize_knowledge():
    """向量化知识库"""
    print("=" * 60)
    print("🦫 海狸语义补强 - 知识库向量化")
    print("=" * 60)
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 初始化数据库
    conn = init_db()
    
    # 初始化意图中心
    init_intent_centers(conn)
    
    # 加载知识
    knowledge = load_knowledge_files()
    print(f"\n📚 加载知识: {len(knowledge)}条")
    
    # 向量化
    success = 0
    for item in knowledge:
        print(f"\n处理: {item['id']}")
        
        # 获取向量
        embedding = get_embedding(item['content'])
        
        if embedding:
            # 存入数据库
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO knowledge VALUES (?, ?, ?, ?, ?)",
                (item['id'], item['category'], item['content'], json.dumps(embedding), datetime.now().isoformat())
            )
            conn.commit()
            success += 1
            print(f"  ✅ 已向量化 (维度: {len(embedding)})")
        else:
            print(f"  ❌ 向量化失败")
    
    conn.close()
    
    print(f"\n" + "=" * 60)
    print(f"✅ 完成: {success}/{len(knowledge)} 条知识已向量化")
    print(f"数据库: {VEC_DB_PATH}")
    print("=" * 60)

if __name__ == "__main__":
    vectorize_knowledge()