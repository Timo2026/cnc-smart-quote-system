#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
CNC 报价参数解析模块

从用户消息中自动提取报价参数：
- 数量
- 材料
- 表面处理
- 公差
"""

import re
from typing import Dict, Optional

class QuoteParamParser:
    """报价参数解析器"""
    
    def __init__(self):
        # 数量匹配模式
        self.quantity_patterns = [
            r'(\d+)\s*件',
            r'(\d+)\s*pcs',
            r'(\d+)\s*个',
            r'数量[：:\s]*(\d+)',
            r'Qty[：:\s]*(\d+)',
            r'^(\d+)$',  # 纯数字
        ]
        
        # 材料关键词映射
        self.material_keywords = {
            '铝6061': ['铝6061', '6061', 'al6061', 'aluminum 6061', '铝合金6061'],
            '铝7075': ['铝7075', '7075', 'al7075', 'aluminum 7075', '铝合金7075'],
            '铝5052': ['铝5052', '5052', 'al5052', '铝合金5052'],
            '不锈钢304': ['不锈钢304', '304', 'sus304', 'stainless 304', 'ss304'],
            '不锈钢316': ['不锈钢316', '316', 'sus316', 'stainless 316', 'ss316'],
            '黄铜': ['黄铜', 'h59', 'h62', 'brass', '铜'],
            '紫铜': ['紫铜', 't1', 't2', 'copper'],
            '碳钢': ['碳钢', '45#', '45号钢', 'q235', 'a3钢', 'carbon steel'],
        }
        
        # 表面处理关键词
        self.surface_keywords = {
            '阳极氧化本色': ['阳极氧化本色', '阳极氧化', '本色阳极', 'anodize', 'anodic'],
            '阳极氧化黑色': ['阳极氧化黑色', '黑色阳极', '黑阳极', 'black anodize', '阳极黑'],
            '阳极氧化': ['阳极氧化', '阳极', '氧化'],
            '镀锌': ['镀锌', '锌', 'galvanize', 'zinc'],
            '镀铬': ['镀铬', '铬', 'chrome', 'chromium'],
            '镀镍': ['镀镍', '镍', 'nickel'],
            '发黑': ['发黑', '发蓝', '氧化发黑', 'black oxide'],
            '喷砂': ['喷砂', '沙', 'sandblast'],
            '抛光': ['抛光', '镜面', 'polish'],
            '喷涂': ['喷涂', '喷漆', 'paint', 'powder coat'],
            '本色': ['本色', '不处理', 'raw', 'natural', '无表面'],
        }
        
        # 公差关键词
        self.tolerance_keywords = {
            '精密': ['精密', '±0.1', '0.1mm', '精密公差', '高精度', 'ra1.6', 'ra 1.6'],
            '普通': ['普通', '一般', '标准', '±0.2', '普通公差'],
            '超精密': ['超精密', '±0.05', '0.05mm', '超高精度', 'ra0.8', 'ra 0.8'],
        }
    
    def parse(self, message: str, defaults: Dict = None) -> Dict:
        """
        从消息中解析报价参数
        
        Args:
            message: 用户消息
            defaults: 默认值
        
        Returns:
            解析后的参数字典
        """
        if defaults is None:
            defaults = {
                'quantity': 1,
                'material': '铝6061',
                'surface': '本色',
                'tolerance': '普通',
            }
        
        result = defaults.copy()
        message_lower = message.lower()
        
        # 解析数量
        quantity = self._extract_quantity(message)
        if quantity is not None:
            result['quantity'] = quantity
        
        # 解析材料
        material = self._extract_material(message)
        if material:
            result['material'] = material
        
        # 解析表面处理
        surface = self._extract_surface(message)
        if surface:
            result['surface'] = surface
        
        # 解析公差
        tolerance = self._extract_tolerance(message)
        if tolerance:
            result['tolerance'] = tolerance
        
        return result
    
    def _extract_quantity(self, message: str) -> Optional[int]:
        """提取数量"""
        for pattern in self.quantity_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                qty = int(match.group(1))
                if qty > 0 and qty <= 100000:  # 合理范围
                    return qty
        return None
    
    def _extract_material(self, message: str) -> Optional[str]:
        """提取材料"""
        message_lower = message.lower()
        for material, keywords in self.material_keywords.items():
            for kw in keywords:
                if kw.lower() in message_lower:
                    return material
        return None
    
    def _extract_surface(self, message: str) -> Optional[str]:
        """提取表面处理"""
        message_lower = message.lower()
        for surface, keywords in self.surface_keywords.items():
            for kw in keywords:
                if kw.lower() in message_lower:
                    return surface
        return None
    
    def _extract_tolerance(self, message: str) -> Optional[str]:
        """提取公差"""
        message_lower = message.lower()
        for tolerance, keywords in self.tolerance_keywords.items():
            for kw in keywords:
                if kw.lower() in message_lower:
                    return tolerance
        return None


# 便捷函数
def parse_quote_params(message: str, defaults: Dict = None) -> Dict:
    """解析报价参数（便捷函数）"""
    parser = QuoteParamParser()
    return parser.parse(message, defaults)


# 测试
if __name__ == "__main__":
    test_messages = [
        "数量10件，材料6061，阳极氧化黑色",
        "30件，不锈钢304",
        "材料铝7075，表面镀锌，公差精密",
        "12个",
        "报价",
        "材料6061，数量10，阳极氧化黑，公差0.1mm，Ra1.6",
    ]
    
    parser = QuoteParamParser()
    
    print("=== 报价参数解析测试 ===")
    print()
    
    for msg in test_messages:
        params = parser.parse(msg)
        print(f"消息: {msg}")
        print(f"解析: 数量={params['quantity']}, 材料={params['material']}, 表面={params['surface']}, 公差={params['tolerance']}")
        print()