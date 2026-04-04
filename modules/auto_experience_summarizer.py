#!/usr/bin/env python3
"""
🦫 OpenClaw CNC报价系统 - 自动经验总结器

功能: 自动生成Skill，发布到ClawHub

作者: 海狸 🦫
日期: 2026-04-04
"""

import json
import os
from datetime import datetime
from typing import Dict, List

# ==================== 配置 ====================

EXPERIENCE_DIR = "/home/admin/.openclaw/workspace/data/experience"
SKILL_TEMPLATE_DIR = "/home/admin/.openclaw/workspace/skills/auto_generated"

# ==================== 经验总结器 ====================

class AutoExperienceSummarizer:
    """自动经验总结器"""
    
    def __init__(self):
        os.makedirs(EXPERIENCE_DIR, exist_ok=True)
        os.makedirs(SKILL_TEMPLATE_DIR, exist_ok=True)
        
        print("✅ 自动经验总结器初始化完成")
        print(f"经验目录: {EXPERIENCE_DIR}")
        print(f"Skill模板目录: {SKILL_TEMPLATE_DIR}")
    
    def summarize_experience(self, task: str, result: Dict) -> Dict:
        """总结经验"""
        
        print(f"\n总结经验: {task}")
        
        # 提取关键信息
        experience = {
            "任务": task,
            "时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "成功": result.get("success", False),
            "关键点": self._extract_key_points(result),
            "教训": self._extract_lessons(result),
            "改进建议": self._extract_improvements(result),
            "可复用": self._check_reusable(result)
        }
        
        # 保存经验文件
        exp_file = os.path.join(EXPERIENCE_DIR, 
            f"experience_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        with open(exp_file, "w") as f:
            json.dump(experience, f, ensure_ascii=False, indent=2)
        
        print(f"  ✅ 经验已保存: {exp_file}")
        
        return experience
    
    def _extract_key_points(self, result: Dict) -> List[str]:
        """提取关键点"""
        key_points = []
        
        if result.get("success"):
            key_points.append("任务执行成功")
        
        if result.get("responses"):
            key_points.append(f"模型数量: {len(result['responses'])}")
        
        if result.get("duration_seconds"):
            key_points.append(f"耗时: {result['duration_seconds']:.1f}秒")
        
        return key_points
    
    def _extract_lessons(self, result: Dict) -> List[str]:
        """提取教训"""
        lessons = []
        
        # 检查失败响应
        for resp in result.get("responses", []):
            if not resp.get("success"):
                lessons.append(f"{resp['role']}调用失败: {resp.get('error', '未知错误')}")
        
        return lessons
    
    def _extract_improvements(self, result: Dict) -> List[str]:
        """提取改进建议"""
        improvements = []
        
        # 基于失败情况生成改进建议
        for resp in result.get("responses", []):
            if not resp.get("success"):
                improvements.append(f"修复{resp['role']}API调用问题")
        
        return improvements
    
    def _check_reusable(self, result: Dict) -> bool:
        """检查是否可复用"""
        # 如果有缓存文件，则可复用
        return len(result.get("cache_files", [])) > 0
    
    def generate_skill(self, experience: Dict) -> str:
        """生成Skill模板"""
        
        skill_name = f"auto_skill_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        skill_dir = os.path.join(SKILL_TEMPLATE_DIR, skill_name)
        os.makedirs(skill_dir, exist_ok=True)
        
        # 生成SKILL.md
        skill_md = f"""---
name: {skill_name}
version: 1.0.0
description: |
  自动生成的Skill - {experience['任务']}
  生成时间: {experience['时间']}
author:
  name: 海狸 (Beaver)
  alias: AutoExperienceSummarizer
---

# {skill_name}

## 任务描述
{experience['任务']}

## 关键点
{chr(10).join(['- ' + kp for kp in experience['关键点']])}

## 教训
{chr(10).join(['- ' + lesson for lesson in experience['教训']]) if experience['教训'] else '无'}

## 改进建议
{chr(10).join(['- ' + imp for imp in experience['改进建议']]) if experience['改进建议'] else '无'}

## 可复用性
{experience['可复用']}

---
*此Skill由AutoExperienceSummarizer自动生成*
"""
        
        skill_file = os.path.join(skill_dir, "SKILL.md")
        with open(skill_file, "w") as f:
            f.write(skill_md)
        
        print(f"  ✅ Skill已生成: {skill_file}")
        
        return skill_dir
    
    def prepare_clawhub_publish(self, skill_dir: str) -> Dict:
        """准备ClawHub发布"""
        
        print(f"\n准备ClawHub发布: {skill_dir}")
        
        publish_info = {
            "skill_dir": skill_dir,
            "status": "ready",
            "clawhub_url": "https://clawhub.com",
            "publish_command": f"clawhub publish {skill_dir}",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        # 保存发布信息
        publish_file = os.path.join(skill_dir, "publish_info.json")
        with open(publish_file, "w") as f:
            json.dump(publish_info, f, ensure_ascii=False, indent=2)
        
        print(f"  ✅ 发布信息已保存")
        print(f"  发布命令: clawhub publish {skill_dir}")
        
        return publish_info

# ==================== 测试运行 ====================

if __name__ == "__main__":
    print("=" * 60)
    print("🦫 自动经验总结器测试")
    print("=" * 60)
    
    summarizer = AutoExperienceSummarizer()
    
    # 测试数据
    test_result = {
        "success": True,
        "responses": [
            {"role": "架构师", "success": True, "content": "方案设计完成"},
            {"role": "审核者", "success": False, "error": "API验证失败"},
            {"role": "仲裁者", "success": True, "content": "决策完成"}
        ],
        "duration_seconds": 15.5,
        "cache_files": ["cache1.json", "cache2.json"]
    }
    
    # 总结经验
    experience = summarizer.summarize_experience("4模型线性对抗测试", test_result)
    
    # 生成Skill
    skill_dir = summarizer.generate_skill(experience)
    
    # 准备ClawHub发布
    publish_info = summarizer.prepare_clawhub_publish(skill_dir)
    
    print("\n" + "=" * 60)
    print("✅ 自动经验总结器测试完成")
    print("=" * 60)