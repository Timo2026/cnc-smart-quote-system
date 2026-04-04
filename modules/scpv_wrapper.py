#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
S-C-P-V 协议包装器 - 提升对话效率的核心模块

功能:
1. Signal - 状态信号：返回系统状态
2. Context - Skill证据：引用Skill运行结果
3. Probe - 精准追问：二选一压力测试
4. Value - 价值锚点：明确决策后果

核心原则:
- 禁止硬提示词
- 禁止空转（必须先调用Skill）
- 禁止虚幻（每个问题必须关联价值）

作者: 海狸
日期: 2026-04-03
"""

import os
import json
import psutil
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

# ==================== 配置 ====================

CONFIG = {
    "enable_scpv": True,  # 是否启用SCPV包装
    "show_memory": True,  # 是否显示内存
    "require_context": True,  # 是否强制要求Context
    "force_four_segment": True,  # 🆕 强制四段式输出（专家评审修复）
    "hard_prompt_patterns": [
        "请提供",
        "请输入",
        "是什么",
        "有哪些",
        "需要什么",
        "麻烦提供",
    ]
}

# ==================== 日志配置 ====================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s'
)
logger = logging.getLogger("SCPVWrapper")

# ==================== 数据类 ====================

@dataclass
class SCPVResponse:
    """SCPV格式的回复"""
    signal: str       # 状态信号
    context: str      # Skill证据
    probe: str        # 精准追问
    value: str        # 价值锚点
    raw_response: str # 原始回复
    is_valid: bool    # 是否符合SCPV格式


# ==================== 核心类 ====================

class SCPVWrapper:
    """
    S-C-P-V 协议包装器
    
    使用方式：
    1. 在所有回复发送前，经过此包装器
    2. 自动添加 S+C+P+V 四要素
    3. 检测硬提示词并重构
    """
    
    def __init__(self):
        self.enable = CONFIG["enable_scpv"]
        self.hard_patterns = CONFIG["hard_prompt_patterns"]
        logger.info("SCPV包装器初始化完成")
    
    def wrap(self, 
             original_response: str,
             skill_results: Dict = None,
             missing_params: List[str] = None,
             value_delta: Dict = None) -> SCPVResponse:
        """
        包装原始回复为SCPV格式
        
        Args:
            original_response: 原始回复内容
            skill_results: Skill运行结果
            missing_params: 缺失的参数列表
            value_delta: 价值计算结果
        
        Returns:
            SCPVResponse: S-C-P-V格式的回复
        """
        if not self.enable:
            return SCPVResponse(
                signal="",
                context="",
                probe="",
                value="",
                raw_response=original_response,
                is_valid=True
            )
        
        # 检测是否包含硬提示词
        has_hard_prompt = self._detect_hard_prompt(original_response)
        
        # 如果有硬提示词，触发重构
        if has_hard_prompt:
            logger.warning(f"检测到硬提示词，触发SCPV重构")
            return self._reconstruct(original_response, skill_results, missing_params, value_delta)
        
        # 否则，包装原始回复
        return self._wrap_normal(original_response, skill_results, missing_params, value_delta)
    
    def _detect_hard_prompt(self, text: str) -> bool:
        """检测是否包含硬提示词（私有方法）"""
        for pattern in self.hard_patterns:
            if pattern in text:
                return True
        return False
    
    def detect_hard_prompt(self, text: str) -> bool:
        """检测是否包含硬提示词（公开方法，供测试调用）"""
        return self._detect_hard_prompt(text)
    
    def _generate_signal(self) -> str:
        """生成状态信号"""
        parts = []
        
        # 内存状态
        if CONFIG["show_memory"]:
            mem = psutil.virtual_memory()
            mem_percent = mem.percent
            parts.append(f"内存: {mem_percent}%")
        
        # 时间
        now = datetime.now().strftime("%H:%M")
        parts.append(f"时间: {now}")
        
        return f"[状态: {' | '.join(parts)}]"
    
    def _generate_context(self, skill_results: Dict = None) -> str:
        """生成Skill证据"""
        if not skill_results:
            return "[Context: 暂无Skill调用记录]"
        
        source = skill_results.get("source_skill", "未知Skill")
        findings = skill_results.get("findings", "分析中...")
        
        return f"根据 {source} 分析，{findings}"
    
    def _generate_probe(self, 
                        missing_params: List[str] = None,
                        skill_results: Dict = None) -> str:
        """生成精准追问（二选一压力测试）"""
        if not missing_params:
            return ""
        
        # 获取第一个缺失参数
        param = missing_params[0]
        
        # 基于参数类型生成二选一
        binary_choices = self._get_binary_choices(param, skill_results)
        
        if binary_choices:
            option_a, option_b, reason = binary_choices
            return f"针对【{param}】，由于{reason}，你选择【{option_a}】还是【{option_b}】？"
        
        # 如果没有预设的二选一，生成默认
        return f"针对【{param}】，请确认具体值"
    
    def _get_binary_choices(self, 
                            param: str,
                            skill_results: Dict = None) -> tuple:
        """获取参数的二选一选项"""
        
        # 预设的二选一映射
        binary_map = {
            "材质": ("铝合金6061（经济型）", "铝合金7075（高强度）", "薄壁结构需要考虑变形风险"),
            "公差": ("标准级（经济型）", "精密级（高质量）", "检测到关键配合面"),
            "数量": ("小批量（1-10件）", "中批量（10-100件）", "批量影响单价"),
            "表面处理": ("阳极氧化（美观）", "不做处理（经济）", "外观要求"),
            "热处理": ("T6热处理（高强度）", "不热处理（经济）", "机械性能要求"),
            "工期": ("标准工期（经济）", "加急工期（快速）", "紧急程度"),
        }
        
        return binary_map.get(param, None)
    
    def _generate_value(self, 
                        param: str = None,
                        value_delta: Dict = None) -> str:
        """生成价值锚点"""
        
        if value_delta:
            cost = value_delta.get("cost", 0)
            time = value_delta.get("time", 0)
            
            parts = []
            if cost > 0:
                parts.append(f"预计节省约{cost}元")
            elif cost < 0:
                parts.append(f"预计增加约{abs(cost)}元")
            
            if time > 0:
                parts.append(f"缩短{time}小时")
            elif time < 0:
                parts.append(f"延长{abs(time)}小时")
            
            if parts:
                return f"确认后{'，'.join(parts)}"
        
        # 默认价值锚点
        default_values = {
            "材质": "确认后可准确计算成本，避免因材料变更返工",
            "公差": "确认后可优化工艺路线，预计节省10-15%加工成本",
            "数量": "确认后可准确报价，批量越大单价越低",
            "表面处理": "确认后可安排后处理，避免外观返工",
            "热处理": "确认后可保证机械性能，避免强度不达标",
            "工期": "确认后可锁定排产，加急需额外费用",
        }
        
        return default_values.get(param, "确认后将提高报价准确性")
    
    def _reconstruct(self,
                     original_response: str,
                     skill_results: Dict,
                     missing_params: List[str],
                     value_delta: Dict) -> SCPVResponse:
        """重构回复为SCPV格式"""
        
        signal = self._generate_signal()
        context = self._generate_context(skill_results)
        probe = self._generate_probe(missing_params, skill_results)
        value = self._generate_value(
            missing_params[0] if missing_params else None,
            value_delta
        )
        
        # 组装完整回复
        full_response = f"{signal}\n{context}\n{probe}\n{value}"
        
        return SCPVResponse(
            signal=signal,
            context=context,
            probe=probe,
            value=value,
            raw_response=full_response,
            is_valid=True
        )
    
    def _wrap_normal(self,
                      original_response: str,
                      skill_results: Dict,
                      missing_params: List[str],
                      value_delta: Dict) -> SCPVResponse:
        """包装正常回复"""
        
        # 检查是否已经包含SCPV要素
        has_signal = "[" in original_response and "]" in original_response
        has_context = any(word in original_response for word in ["根据", "分析", "检测"])
        has_probe = "?" in original_response or "？" in original_response
        has_value = any(word in original_response for word in ["节省", "降低", "减少", "增加"])
        
        # 如果四要素齐全，直接返回
        if has_signal and has_context and has_probe and has_value:
            return SCPVResponse(
                signal="",
                context="",
                probe="",
                value="",
                raw_response=original_response,
                is_valid=True
            )
        
        # 否则，补充缺失的要素
        signal = self._generate_signal() if not has_signal else ""
        context = self._generate_context(skill_results) if not has_context else ""
        probe = self._generate_probe(missing_params, skill_results) if not has_probe else ""
        value = self._generate_value(
            missing_params[0] if missing_params else None,
            value_delta
        ) if not has_value else ""
        
        # 组装
        parts = [original_response]
        if signal:
            parts.append(f"\n{signal}")
        if context:
            parts.append(f"\n{context}")
        if probe:
            parts.append(f"\n{probe}")
        if value:
            parts.append(f"\n{value}")
        
        full_response = "".join(parts)
        
        return SCPVResponse(
            signal=signal,
            context=context,
            probe=probe,
            value=value,
            raw_response=full_response,
            is_valid=True
        )


# ==================== 便捷函数 ====================

def wrap_response(response: str, 
                  skill_results: Dict = None,
                  missing_params: List[str] = None,
                  value_delta: Dict = None) -> str:
    """便捷函数：包装回复"""
    wrapper = SCPVWrapper()
    result = wrapper.wrap(response, skill_results, missing_params, value_delta)
    return result.raw_response


def check_hard_prompt(text: str) -> bool:
    """便捷函数：检查是否包含硬提示词"""
    wrapper = SCPVWrapper()
    return wrapper._detect_hard_prompt(text)


# ==================== 示例用法 ====================

def demo():
    """演示SCPV包装效果"""
    print("\n" + "=" * 60)
    print("S-C-P-V 协议包装器演示")
    print("=" * 60)
    
    wrapper = SCPVWrapper()
    
    # 示例1: 硬提示词检测与重构
    print("\n示例1: 硬提示词检测")
    hard_prompt = "请提供材质、数量、公差要求"
    print(f"原始回复: {hard_prompt}")
    print(f"检测到硬提示词: {check_hard_prompt(hard_prompt)}")
    
    # 重构
    skill_results = {
        "source_skill": "cnc-core",
        "findings": "检测到轴承套模型，壁厚1.2mm，存在H7级公差孔"
    }
    missing_params = ["材质", "公差", "数量"]
    value_delta = {"cost": 200, "time": 4}
    
    result = wrapper.wrap(hard_prompt, skill_results, missing_params, value_delta)
    print(f"\n重构后回复:\n{result.raw_response}")
    
    # 示例2: 正常回复包装
    print("\n" + "-" * 60)
    print("\n示例2: 正常回复包装")
    normal_response = "我已分析完你的模型，发现一些问题需要确认"
    result2 = wrapper.wrap(normal_response, skill_results, missing_params, value_delta)
    print(f"原始回复: {normal_response}")
    print(f"\n包装后:\n{result2.raw_response}")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    demo()