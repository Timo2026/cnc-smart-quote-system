#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
美工师傅模块 - mini模型输出优化

功能：
1. 在最终输出前调用 qwen2.5:0.5b（本地494M模型）
2. 优化格式：添加emoji、调整排版、润色语言
3. 确保输出"细致、精致、极致"

流程：
报价结果 → 美工师傅优化 → 最终输出

版本: v1.0
作者: 海狸 🦫
"""

import requests
import json
import logging
from typing import Dict, Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ArtisanMaster")

# 本地Ollama配置
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:0.5b"  # 494M本地模型

# 美工优化提示词
ARTISAN_PROMPT = """
你是美工师傅，任务是对报价输出进行最后美化。

优化规则：
1. 保持原有格式结构不变
2. 适当添加emoji（标题前）
3. 确保表格对齐
4. 保留所有数字准确
5. 结尾添加海狸标识

输入示例：
📊 报价完成！
🏷️ 订单号: MANUAL-xxx
🔩 材料: SUS304

输出示例：
📊 报价完成！

🏷️ 订单号: MANUAL-xxx
🔩 材料: SUS304

🦫 海狸 | 靠得住、能干事、在状态

---

请美化以下内容（保持格式，只做微调）：
"""


class ArtisanMaster:
    """美工师傅 - 输出优化器"""
    
    def __init__(self):
        self.url = OLLAMA_URL
        self.model = OLLAMA_MODEL
        logger.info(f"美工师傅初始化完成 (模型: {self.model})")
    
    def polish(self, raw_output: str, context: Dict = None) -> str:
        """
        美化输出
        
        Args:
            raw_output: 原始输出内容
            context: 上下文信息（可选）
        
        Returns:
            优化后的输出
        """
        # 检查是否需要优化
        if not self._need_polish(raw_output):
            logger.info("内容已优化，跳过")
            return raw_output
        
        # 调用mini模型
        logger.info("🎨 美工师傅开始优化...")
        
        try:
            prompt = ARTISAN_PROMPT + "\n" + raw_output
            
            response = requests.post(
                self.url,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,  # 低温度保证稳定
                        "num_predict": 500   # 控制输出长度
                    }
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                polished = result.get("response", raw_output)
                logger.info("✅ 美工优化完成")
                return self._ensure_identity(polished)
            else:
                logger.warning(f"美工优化失败: {response.status_code}")
                return self._quick_polish(raw_output)
                
        except Exception as e:
            logger.error(f"美工优化异常: {e}")
            return self._quick_polish(raw_output)
    
    def _need_polish(self, text: str) -> bool:
        """判断是否需要优化"""
        # 已有emoji、表格、标识 → 不需要
        has_emoji = any(c in text for c in "📊💰🔧✅🦫")
        has_table = "|" in text and "---" in text
        has_identity = "海狸" in text
        
        return not (has_emoji and has_table and has_identity)
    
    def _quick_polish(self, text: str) -> str:
        """快速优化（备用方案）"""
        # 添加基本格式
        lines = []
        
        # 标题
        if "报价" in text:
            lines.append("📊 报价结果\n")
        
        # 内容
        lines.append(text)
        
        # 表格（如果有数字）
        import re
        prices = re.findall(r'¥?(\d+\.?\d*)元', text)
        if prices:
            lines.append("\n| 项目 | 金额 |")
            lines.append("|------|------|")
            for i, price in enumerate(prices[:3]):
                labels = ["总价", "材料费", "加工费"]
                lines.append(f"| 💰 {labels[i]} | ¥{price} |")
        
        # 身份标识
        lines.append("\n🦫 海狸 | 靠得住、能干事、在状态")
        
        return "\n".join(lines)
    
    def _ensure_identity(self, text: str) -> str:
        """确保有身份标识"""
        if "海狸" not in text:
            text += "\n\n🦫 海狸 | 靠得住、能干事、在状态"
        return text


# ==================== 便捷接口 ====================

_artisan = None

def get_artisan() -> ArtisanMaster:
    """获取美工师傅实例"""
    global _artisan
    if _artisan is None:
        _artisan = ArtisanMaster()
    return _artisan


def polish_output(raw_output: str, context: Dict = None) -> str:
    """快速接口：美化输出"""
    return get_artisan().polish(raw_output, context)


# ==================== 测试 ====================

if __name__ == "__main__":
    print("=" * 60)
    print("🎨 美工师傅测试")
    print("=" * 60)
    
    artisan = get_artisan()
    
    # 测试案例
    test_outputs = [
        "报价完成！总价2026.06元，材料费3.7元，加工费2298.64元，交期7天。",
        "检测到轴承套模型，建议使用铝合金6061，预计成本较低。",
    ]
    
    for i, raw in enumerate(test_outputs, 1):
        print(f"\n测试 {i}:")
        print(f"原始: {raw}")
        print(f"\n优化后:")
        polished = artisan.polish(raw)
        print(polished)
        print("-" * 60)
    
    print("=" * 60)