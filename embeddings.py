#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
embeddings.py - DashScope 嵌入服务
版本: v1.0
功能: 直接调用阿里云嵌入模型，绕过OpenClaw网关
"""

import os
import logging
from typing import List, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Embeddings")

# 尝试导入dashscope
try:
    import dashscope
    from dashscope import TextEmbedding
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False
    logger.warning("dashscope库未安装，请运行: pip install dashscope")


class EmbeddingService:
    """嵌入服务"""
    
    def __init__(self, api_key: str = None):
        """
        初始化嵌入服务
        
        Args:
            api_key: DashScope API Key (可选，默认从环境变量读取)
        """
        self.api_key = api_key or os.environ.get("DASHSCOPE_API_KEY")
        self.available = False
        self.model = "text-embedding-v2"  # 默认模型
        
        if not DASHSCOPE_AVAILABLE:
            logger.error("dashscope库不可用")
            return
        
        if not self.api_key:
            logger.warning("未配置DASHSCOPE_API_KEY")
            return
        
        # 设置API Key
        dashscope.api_key = self.api_key
        
        # 测试连接
        self._test_connection()
    
    def _test_connection(self) -> bool:
        """测试API连接"""
        try:
            result = self.get_embedding("测试")
            if result:
                self.available = True
                logger.info(f"✅ 嵌入服务可用，向量维度: {len(result)}")
                return True
        except Exception as e:
            logger.error(f"❌ 嵌入服务测试失败: {e}")
        return False
    
    def get_embedding(self, text: str) -> Optional[List[float]]:
        """
        获取文本的向量表示
        
        Args:
            text: 输入文本
            
        Returns:
            向量列表 (1536维) 或 None
        """
        if not DASHSCOPE_AVAILABLE or not self.api_key:
            return None
        
        try:
            response = TextEmbedding.call(
                model=self.model,
                input=text
            )
            
            if response.status_code == 200:
                return response.output['embeddings'][0]['embedding']
            else:
                logger.error(f"嵌入失败: {response.code} - {response.message}")
                return None
                
        except Exception as e:
            logger.error(f"获取嵌入异常: {e}")
            return None
    
    def get_embeddings(self, texts: List[str]) -> Optional[List[List[float]]]:
        """
        批量获取向量
        
        Args:
            texts: 文本列表
            
        Returns:
            向量列表
        """
        if not DASHSCOPE_AVAILABLE or not self.api_key:
            return None
        
        try:
            response = TextEmbedding.call(
                model=self.model,
                input=texts
            )
            
            if response.status_code == 200:
                return [e['embedding'] for e in response.output['embeddings']]
            else:
                logger.error(f"批量嵌入失败: {response.code}")
                return None
                
        except Exception as e:
            logger.error(f"批量嵌入异常: {e}")
            return None
    
    def get_status(self) -> dict:
        """获取服务状态"""
        return {
            "available": self.available,
            "model": self.model,
            "api_key_configured": bool(self.api_key),
            "dashscope_installed": DASHSCOPE_AVAILABLE
        }


def create_quote_description(
    material: str,
    volume_cm3: float,
    quantity: int,
    complexity: str = None,
    tolerance: str = None,
    surface_treatment: str = None
) -> str:
    """
    创建报价描述文本（用于向量化）
    
    Args:
        material: 材料
        volume_cm3: 体积(cm³)
        quantity: 数量
        complexity: 复杂度
        tolerance: 公差等级
        surface_treatment: 表面处理
        
    Returns:
        描述文本
    """
    parts = [
        f"材料{material}",
        f"体积{volume_cm3:.1f}立方厘米" if volume_cm3 else "体积未知",
        f"数量{quantity}件",
    ]
    
    if complexity:
        parts.append(f"复杂度{complexity}")
    if tolerance:
        parts.append(f"公差{tolerance}")
    if surface_treatment:
        parts.append(f"表面{surface_treatment}")
    
    return " ".join(parts)


# 测试代码
if __name__ == "__main__":
    print("=== 嵌入服务测试 ===\n")
    
    service = EmbeddingService()
    
    print("服务状态:")
    print(f"  可用: {service.available}")
    print(f"  API Key已配置: {bool(service.api_key)}")
    
    if service.available:
        # 测试单个文本
        desc = create_quote_description("AL6061", 100, 10, "简单", "普通")
        print(f"\n测试文本: {desc}")
        
        embedding = service.get_embedding(desc)
        if embedding:
            print(f"✅ 向量维度: {len(embedding)}")
            print(f"   前5维: {embedding[:5]}")
        
        # 批量测试
        texts = [
            create_quote_description("AL6061", 50, 5, "简单", "普通"),
            create_quote_description("SUS304", 200, 20, "复杂", "精密"),
        ]
        
        embeddings = service.get_embeddings(texts)
        if embeddings:
            print(f"\n✅ 批量嵌入成功: {len(embeddings)} 个向量")
    else:
        print("\n❌ 嵌入服务不可用")
        print("请检查:")
        print("  1. DASHSCOPE_API_KEY 环境变量是否设置")
        print("  2. API Key是否有效")
        print("  3. dashscope库是否安装")