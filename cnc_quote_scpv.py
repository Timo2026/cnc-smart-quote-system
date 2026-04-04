#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价系统 - SCPV集成版

将S-C-P-V协议集成到报价流程
"""

import os
import sys

# 添加模块路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.scpv_wrapper import SCPVWrapper, wrap_response


class CNCQuoteWithSCPV:
    """集成SCPV协议的CNC报价系统"""
    
    def __init__(self):
        self.scpv = SCPVWrapper()
        print("CNC报价系统初始化完成 (SCPV已启用)")
    
    def quote(self, user_input: str, step_file: str = None) -> str:
        """
        报价入口 - 使用SCPV协议
        
        原始流程：直接回复
        改进流程：经过SCPV包装
        """
        
        # 模拟Skill调用结果
        skill_results = {
            "source_skill": "cnc-core",
            "findings": self._analyze_step(step_file) if step_file else "模型分析中"
        }
        
        # 识别缺失参数
        missing_params = self._detect_missing_params(user_input)
        
        # 计算价值
        value_delta = self._calculate_value(missing_params)
        
        # 原始回复（硬提示词版本）
        original_response = self._generate_original_response(missing_params)
        
        # SCPV包装
        scpv_response = self.scpv.wrap(
            original_response,
            skill_results,
            missing_params,
            value_delta
        )
        
        return scpv_response.raw_response
    
    def _analyze_step(self, step_file: str) -> str:
        """分析STEP文件"""
        # 模拟分析结果
        return "检测到轴承套模型，壁厚1.2mm，存在H7级公差孔，深孔特征"
    
    def _detect_missing_params(self, user_input: str) -> list:
        """检测缺失参数"""
        missing = []
        
        keywords = {
            "材质": ["铝", "钢", "铜", "材质", "6061", "7075"],
            "数量": ["个", "件", "数量"],
            "公差": ["公差", "精度", "H7", "H6"],
            "工期": ["工期", "交期", "急", "快"],
        }
        
        for param, words in keywords.items():
            if not any(word in user_input for word in words):
                missing.append(param)
        
        return missing
    
    def _calculate_value(self, missing_params: list) -> dict:
        """计算价值"""
        # 基于缺失参数计算影响
        cost = len(missing_params) * 100
        time = len(missing_params) * 2
        return {"cost": cost, "time": time}
    
    def _generate_original_response(self, missing_params: list) -> str:
        """生成原始回复（硬提示词版本）"""
        if not missing_params:
            return "参数完整，正在生成报价..."
        
        params_str = "、".join(missing_params)
        return f"请提供以下信息：{params_str}"


# ==================== 演示 ====================

def demo_quote():
    """演示报价流程"""
    print("\n" + "=" * 60)
    print("CNC报价系统 - SCPV集成演示")
    print("=" * 60)
    
    system = CNCQuoteWithSCPV()
    
    # 测试场景
    test_cases = [
        ("这个轴承套帮我报个价，急用", None),
        ("铝合金轴承套，50个", "bearing.step"),
        ("我要报价", None),
    ]
    
    for i, (user_input, step_file) in enumerate(test_cases, 1):
        print(f"\n场景 {i}: {user_input}")
        print("-" * 50)
        
        response = system.quote(user_input, step_file)
        print(response)
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    demo_quote()