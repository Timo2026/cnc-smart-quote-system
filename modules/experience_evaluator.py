#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧠 经验价值评估器 - 评估薅羊毛的价值

功能: 
1. 算力资源型评估 (Token额度)
2. 经验知识型评估 (Skill设计)
3. 优先级排序

作者: 海狸 🦫
日期: 2026-04-03
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

# ==================== 价值评估模型 ====================

@dataclass
class ValueScore:
    """价值评分"""
    platform: str
    token_value: float      # 算力价值 (0-100)
    knowledge_value: float  # 知识价值 (0-100)
    stability: float        # 稳定性 (0-100)
    ease_of_use: float      # 易用性 (0-100)
    total_score: float      # 综合得分
    priority: str           # 优先级
    recommendation: str     # 推荐用途


class ExperienceEvaluator:
    """经验价值评估器"""
    
    def __init__(self):
        self.platforms_config = self._load_platforms_config()
    
    def _load_platforms_config(self) -> Dict:
        """加载平台配置"""
        return {
            "腾讯QClaw": {
                "free_quota": 40000000,  # 4000万token/天
                "quota_type": "daily",
                "skills_count": 0,
                "features": ["微信直连", "内置模型"],
                "type": "算力资源型"
            },
            "阿里云百炼": {
                "free_quota": 70000000,  # 7000万token
                "quota_type": "one_time",
                "skills_count": 0,
                "features": ["模型全", "试验场"],
                "type": "算力资源型"
            },
            "智谱AutoClaw": {
                "free_quota": 0,
                "quota_type": "none",
                "skills_count": 50,  # 50+预置Skills
                "features": ["开箱即用", "最佳实践"],
                "type": "经验知识型"
            },
            "JVS Claw": {
                "free_quota": 8000,  # 8000 Credits
                "quota_type": "credits",
                "skills_count": 0,
                "features": ["内测环境", "独立测试"],
                "type": "算力资源型"
            },
            "超算互联网": {
                "free_quota": 10000000,  # 1000万token
                "quota_type": "one_time",
                "skills_count": 0,
                "features": ["备用资源"],
                "type": "算力资源型"
            }
        }
    
    def evaluate_platform(self, platform_name: str) -> ValueScore:
        """评估单个平台价值"""
        config = self.platforms_config.get(platform_name, {})
        
        # 计算算力价值 (Token越多分越高)
        token_value = self._calc_token_value(
            config.get("free_quota", 0),
            config.get("quota_type", "none")
        )
        
        # 计算知识价值 (Skills越多分越高)
        knowledge_value = self._calc_knowledge_value(
            config.get("skills_count", 0),
            config.get("features", [])
        )
        
        # 稳定性评估
        stability = 70.0  # 默认值
        
        # 易用性评估
        ease_of_use = 75.0  # 默认值
        
        # 综合得分 (加权平均)
        total_score = (
            token_value * 0.3 +
            knowledge_value * 0.3 +
            stability * 0.2 +
            ease_of_use * 0.2
        )
        
        # 确定优先级
        if total_score >= 80:
            priority = "P0 - 立即使用"
        elif total_score >= 60:
            priority = "P1 - 重点使用"
        elif total_score >= 40:
            priority = "P2 - 适度使用"
        else:
            priority = "P3 - 备选资源"
        
        # 推荐用途
        recommendation = self._get_recommendation(config.get("type", ""), total_score)
        
        return ValueScore(
            platform=platform_name,
            token_value=token_value,
            knowledge_value=knowledge_value,
            stability=stability,
            ease_of_use=ease_of_use,
            total_score=total_score,
            priority=priority,
            recommendation=recommendation
        )
    
    def _calc_token_value(self, quota: int, quota_type: str) -> float:
        """计算算力价值"""
        if quota == 0:
            return 0.0
        
        # 基础分 = log10(quota) * 10
        base_score = min(100, (len(str(quota)) - 1) * 10)
        
        # 类型加成
        type_bonus = {
            "daily": 20,      # 每日刷新，价值最高
            "one_time": 10,   # 一次性，价值中等
            "credits": 5,     # 积分制，价值一般
            "none": 0
        }
        
        return min(100, base_score + type_bonus.get(quota_type, 0))
    
    def _calc_knowledge_value(self, skills_count: int, features: List[str]) -> float:
        """计算知识价值"""
        # Skills数量贡献
        skills_score = min(100, skills_count * 2)
        
        # 功能特性贡献
        feature_keywords = ["最佳实践", "开箱即用", "预置", "模板"]
        feature_score = sum(10 for f in features if any(k in f for k in feature_keywords))
        
        return min(100, skills_score + feature_score)
    
    def _get_recommendation(self, platform_type: str, score: float) -> str:
        """获取推荐用途"""
        if platform_type == "算力资源型":
            if score >= 80:
                return "主力跑量，压力测试，批量处理"
            else:
                return "备用资源，适度使用"
        elif platform_type == "经验知识型":
            if score >= 80:
                return "深入研究，Skill设计借鉴"
            else:
                return "适度参考，学习借鉴"
        else:
            return "按需使用"
    
    def evaluate_all(self) -> List[ValueScore]:
        """评估所有平台"""
        results = []
        for platform_name in self.platforms_config:
            score = self.evaluate_platform(platform_name)
            results.append(score)
        
        # 按综合得分排序
        results.sort(key=lambda x: x.total_score, reverse=True)
        return results
    
    def generate_report(self) -> str:
        """生成评估报告"""
        results = self.evaluate_all()
        
        report = f"""# 🧠 经验价值评估报告

> 评估时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

## 📊 平台价值排名

| 排名 | 平台 | 综合得分 | 优先级 | 推荐用途 |
|------|------|----------|--------|----------|
"""
        
        for i, r in enumerate(results, 1):
            report += f"| {i} | {r.platform} | {r.total_score:.1f} | {r.priority} | {r.recommendation} |\n"
        
        report += f"""
---

## 🎯 使用建议

### P0 - 立即使用
"""
        
        for r in results:
            if r.priority.startswith("P0"):
                report += f"- **{r.platform}** ({r.total_score:.1f}分): {r.recommendation}\n"
        
        report += "\n### P1 - 重点使用\n"
        
        for r in results:
            if r.priority.startswith("P1"):
                report += f"- **{r.platform}** ({r.total_score:.1f}分): {r.recommendation}\n"
        
        report += """
---

🦫 海狸 | 靠得住、能干事、在状态
"""
        
        return report


# ==================== 主函数 ====================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧠 经验价值评估器")
    print("=" * 60)
    
    evaluator = ExperienceEvaluator()
    
    # 评估所有平台
    results = evaluator.evaluate_all()
    
    print("\n📊 平台价值排名:\n")
    for i, r in enumerate(results, 1):
        print(f"{i}. {r.platform}")
        print(f"   综合得分: {r.total_score:.1f}")
        print(f"   优先级: {r.priority}")
        print(f"   推荐: {r.recommendation}")
        print()
    
    # 生成报告
    report = evaluator.generate_report()
    
    # 保存报告
    report_path = os.path.expanduser(
        "~/openclaw/workspace/data/shepherd_results/value_evaluation.md"
    )
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"✅ 报告已保存: {report_path}")
    print("=" * 60)