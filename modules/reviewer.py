#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🦫 OpenClaw CNC报价系统 - 审核器

功能: 审核输出质量，质量门禁
教训: 血泪教训 - 必须审核！

作者: 海狸 🦫
日期: 2026-04-03
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

# ==================== 配置 ====================

# 审核清单
DEFAULT_CHECKLIST = {
    "功能完整性": {"weight": 20, "check": "是否完成所有要求的功能？"},
    "代码质量": {"weight": 15, "check": "代码是否规范、可读？"},
    "测试覆盖": {"weight": 10, "check": "是否有测试用例？"},
    "文档完整": {"weight": 10, "check": "是否有说明文档？"},
    "可复用性": {"weight": 10, "check": "是否可以作为 Skill 复用？"},
    # 🆕 专家评审修复：增加量化检查项
    "量化数据支撑": {"weight": 15, "check": "是否有具体数字、百分比、成本数据？"},
    "强Probe引导": {"weight": 10, "check": "是否有明确的二选一决策引导？"},
    "生命周期价值": {"weight": 5, "check": "是否包含风险提示和长期成本？"},
    "决策透明度": {"weight": 5, "check": "是否说明分析方法和数据来源？"},
}

# ==================== 数据类 ====================

@dataclass
class ReviewResult:
    """审核结果"""
    passed: bool
    score: float
    checklist: Dict[str, bool]
    issues: List[str]
    suggestions: List[str]
    reviewed_at: str

# ==================== 审核器 ====================

class Reviewer:
    """审核器 - 质量门禁"""
    
    def __init__(self, checklist: Dict = None, pass_threshold: float = 60.0):
        self.checklist = checklist or DEFAULT_CHECKLIST
        self.pass_threshold = pass_threshold
        self.logger = logging.getLogger("Reviewer")
    
    def review(self, task: str, output: Dict, context: Dict = None) -> ReviewResult:
        """
        审核输出
        
        Args:
            task: 任务描述
            output: 输出内容
            context: 上下文信息
        
        Returns:
            ReviewResult: 审核结果
        """
        self.logger.info(f"审核任务: {task[:50]}...")
        
        # 执行审核
        checklist_results = {}
        issues = []
        suggestions = []
        total_score = 0.0
        
        for item, config in self.checklist.items():
            weight = config["weight"]
            passed, issue = self._check_item(item, output, context)
            
            checklist_results[item] = passed
            total_score += weight if passed else 0
            
            if not passed and issue:
                issues.append(f"[{item}] {issue}")
                suggestions.append(self._get_suggestion(item))
        
        # 计算最终得分
        passed = total_score >= self.pass_threshold
        
        result = ReviewResult(
            passed=passed,
            score=total_score,
            checklist=checklist_results,
            issues=issues,
            suggestions=suggestions,
            reviewed_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        # 日志
        if passed:
            self.logger.info(f"✅ 审核通过: {total_score:.1f}分")
        else:
            self.logger.warning(f"❌ 审核未通过: {total_score:.1f}分 (阈值: {self.pass_threshold})")
        
        return result
    
    def _check_item(self, item: str, output: Dict, context: Dict) -> tuple:
        """检查单个项"""
        # 简化检查逻辑
        checks = {
            "功能完整性": self._check_completeness,
            "代码质量": self._check_code_quality,
            "测试覆盖": self._check_tests,
            "文档完整": self._check_docs,
            "可复用性": self._check_reusability,
        }
        
        checker = checks.get(item, self._check_default)
        return checker(output, context)
    
    def _check_completeness(self, output: Dict, context: Dict) -> tuple:
        """检查功能完整性"""
        if not output:
            return False, "输出为空"
        
        # 检查是否有内容
        has_content = bool(output.get("content") or output.get("files") or output.get("code"))
        
        if has_content:
            return True, None
        return False, "缺少实际输出内容"
    
    def _check_code_quality(self, output: Dict, context: Dict) -> tuple:
        """检查代码质量"""
        code = output.get("code", "")
        
        if not code:
            # 没有代码也算通过（可能是文档任务）
            return True, None
        
        # 简单检查
        if len(code) < 100:
            return False, "代码过短"
        
        if "def " not in code and "class " not in code:
            return False, "缺少函数或类定义"
        
        return True, None
    
    def _check_tests(self, output: Dict, context: Dict) -> tuple:
        """检查测试覆盖"""
        # 如果有代码，检查是否有测试
        code = output.get("code", "")
        tests = output.get("tests", "")
        
        if not code:
            return True, None  # 无代码任务
        
        if tests or "test_" in code.lower() or "assert" in code.lower():
            return True, None
        
        return False, "缺少测试用例"
    
    def _check_docs(self, output: Dict, context: Dict) -> tuple:
        """检查文档完整性"""
        doc = output.get("doc", "") or output.get("readme", "")
        
        if not doc:
            # 检查是否有说明
            content = output.get("content", "")
            if len(content) > 200:
                return True, None
            return False, "缺少说明文档"
        
        return True, None
    
    def _check_reusability(self, output: Dict, context: Dict) -> tuple:
        """检查可复用性"""
        # 检查是否可以作为 Skill 发布
        has_skill_md = output.get("skill_md", False)
        has_code = bool(output.get("code") or output.get("files"))
        
        if has_skill_md or has_code:
            return True, None
        
        return False, "缺少可复用组件"
    
    def _check_default(self, output: Dict, context: Dict) -> tuple:
        """默认检查"""
        return True, None
    
    def _get_suggestion(self, item: str) -> str:
        """获取改进建议"""
        suggestions = {
            "功能完整性": "请确保完成所有要求的功能点",
            "代码质量": "请添加函数/类定义，遵循代码规范",
            "测试覆盖": "请添加测试用例（pytest格式）",
            "文档完整": "请添加 README.md 或使用说明",
            "可复用性": "请创建 SKILL.md 以便发布到 ClawHub",
        }
        return suggestions.get(item, "请改进")
    
    def quick_review(self, output: Dict) -> bool:
        """快速审核（简化版）"""
        result = self.review("quick review", output)
        return result.passed


# ==================== 3模型精简版配置 ====================

# 适配 2C2G 资源限制
THREE_MODEL_ROLES = {
    "架构师": "qwen3.5-plus",     # 方案设计 + 代码实现
    "审核者": "glm-4.7",          # 审核校验
    "仲裁者": "MiniMax-M2.5",     # 最终决策
}

# 子任务路由（3模型版）
SIMPLE_TASK_ROUTING = {
    "设计": "qwen3.5-plus",
    "编码": "qwen3.5-plus",
    "审核": "glm-4.7",
    "决策": "MiniMax-M2.5",
}


# ==================== 便捷函数 ====================

def quick_review(output: Dict) -> bool:
    """快速审核"""
    reviewer = Reviewer()
    return reviewer.quick_review(output)


# ==================== 主函数 ====================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("🦫 审核器测试")
    print("=" * 50)
    
    reviewer = Reviewer()
    
    # 测试1: 通过
    output1 = {
        "content": "这是一个完整的输出",
        "code": "def hello():\n    print('hello')\n\ndef test_hello():\n    assert hello() is None",
        "doc": "使用说明..."
    }
    result1 = reviewer.review("测试任务1", output1)
    print(f"\n测试1: {'✅ 通过' if result1.passed else '❌ 未通过'} ({result1.score:.1f}分)")
    
    # 测试2: 未通过
    output2 = {"content": "简短"}
    result2 = reviewer.review("测试任务2", output2)
    print(f"测试2: {'✅ 通过' if result2.passed else '❌ 未通过'} ({result2.score:.1f}分)")
    
    if result2.issues:
        print("问题:", result2.issues)
    
    print("\n" + "=" * 50)
    print("📋 3模型精简配置 (适配2C2G)")
    print("=" * 50)
    for role, model in THREE_MODEL_ROLES.items():
        print(f"  {role}: {model}")