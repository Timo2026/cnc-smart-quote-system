#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🦫 OpenClaw CNC报价系统 - Skill 扫描器

功能: 自查现有Skill和文件，避免重复造轮子
教训: 血泪教训 - 先查再写！

作者: 海狸 🦫
日期: 2026-04-03
"""

import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path

# ==================== 配置 ====================

CONFIG = {
    "skills_dir": os.path.expanduser("~/.openclaw/skills"),
    "workspace_dir": os.path.expanduser("~/openclaw/workspace"),
    "clawhub_bin": "clawhub",
}

# ==================== Skill 扫描器 ====================

class SkillScanner:
    """Skill 扫描器 - 避免重复造轮子"""
    
    def __init__(self):
        self.local_skills = []
        self.clawhub_skills = []
        self.workspace_files = []
        self.logger = logging.getLogger("SkillScanner")
    
    def scan_all(self) -> Dict:
        """扫描所有资源"""
        self.scan_local_skills()
        self.scan_clawhub_skills()
        self.scan_workspace_files()
        
        return {
            "local_skills": self.local_skills,
            "clawhub_skills": self.clawhub_skills,
            "workspace_files": self.workspace_files[:50],  # 限制数量
            "total": len(self.local_skills) + len(self.clawhub_skills)
        }
    
    def scan_local_skills(self) -> List[str]:
        """扫描本地 Skill"""
        skills_dir = Path(CONFIG["skills_dir"])
        
        if skills_dir.exists():
            self.local_skills = [d.name for d in skills_dir.iterdir() if d.is_dir()]
            self.logger.info(f"本地 Skill: {len(self.local_skills)} 个")
        
        return self.local_skills
    
    def scan_clawhub_skills(self) -> List[str]:
        """扫描 ClawHub 已安装 Skill"""
        try:
            import subprocess
            result = subprocess.run(
                [CONFIG["clawhub_bin"], "list"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                self.clawhub_skills = [
                    line.split()[0] for line in result.stdout.strip().split('\n')
                    if line.strip() and not line.startswith('NAME')
                ]
                self.logger.info(f"ClawHub Skill: {len(self.clawhub_skills)} 个")
        except Exception as e:
            self.logger.warning(f"ClawHub 扫描失败: {e}")
        
        return self.clawhub_skills
    
    def scan_workspace_files(self) -> List[str]:
        """扫描工作区文件"""
        workspace_dir = Path(CONFIG["workspace_dir"])
        
        if workspace_dir.exists():
            self.workspace_files = [
                str(f.relative_to(workspace_dir))
                for f in workspace_dir.rglob("*")
                if f.is_file() and f.suffix in ['.py', '.md', '.json', '.yml']
            ]
            self.logger.info(f"工作区文件: {len(self.workspace_files)} 个")
        
        return self.workspace_files
    
    def search_skill(self, keyword: str) -> Dict:
        """搜索相关 Skill"""
        relevant = []
        
        # 搜索本地
        for skill in self.local_skills:
            if keyword.lower() in skill.lower():
                relevant.append({"name": skill, "source": "local"})
        
        # 搜索 ClawHub
        for skill in self.clawhub_skills:
            if keyword.lower() in skill.lower():
                relevant.append({"name": skill, "source": "clawhub"})
        
        # 搜索工作区
        for file in self.workspace_files:
            if keyword.lower() in file.lower():
                relevant.append({"name": file, "source": "workspace"})
        
        return {
            "keyword": keyword,
            "results": relevant[:10],  # 限制10个
            "total": len(relevant)
        }
    
    def check_existing(self, task_type: str) -> Optional[str]:
        """检查是否有现成的 Skill 可用"""
        # 任务类型映射
        type_keywords = {
            "报价": ["quote", "cnc", "报价"],
            "对抗": ["adversarial", "对抗", "辩论"],
            "爬虫": ["scraper", "crawl", "爬虫"],
            "测试": ["test", "测试"],
            "文档": ["doc", "文档", "markdown"],
        }
        
        keywords = type_keywords.get(task_type, [task_type])
        
        for keyword in keywords:
            result = self.search_skill(keyword)
            if result["total"] > 0:
                return result["results"][0]["name"]
        
        return None


# ==================== 简化函数 ====================

def quick_scan() -> Dict:
    """快速扫描"""
    scanner = SkillScanner()
    return scanner.scan_all()


def find_skill(keyword: str) -> Optional[str]:
    """查找 Skill"""
    scanner = SkillScanner()
    scanner.scan_all()
    result = scanner.search_skill(keyword)
    return result["results"][0]["name"] if result["total"] > 0 else None


# ==================== 主函数 ====================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("🦫 Skill 扫描器")
    print("=" * 50)
    
    scanner = SkillScanner()
    result = scanner.scan_all()
    
    print(f"\n本地 Skill: {len(result['local_skills'])} 个")
    print(f"ClawHub Skill: {len(result['clawhub_skills'])} 个")
    print(f"工作区文件: {len(result['workspace_files'])} 个")
    
    # 测试搜索
    print("\n测试搜索 'cnc':")
    search_result = scanner.search_skill("cnc")
    for item in search_result["results"]:
        print(f"  - {item['name']} ({item['source']})")
    
    print("\n" + "=" * 50)