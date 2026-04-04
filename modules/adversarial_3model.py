#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🦫 OpenClaw CNC报价系统 - 3模型精简版对抗引擎

适配 2C2G 资源限制
10模型 → 3模型，降低内存和API压力

作者: 海狸 🦫
日期: 2026-04-03
"""

import json
import time
import os
import logging
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

# 🆕 导入真实API客户端
from .model_api_client import ModelAPIClient, APIResponse

# ==================== 3模型配置 ====================
# 2026-04-03 更新: 集成MiniMax M2.7-highspeed (Token Plan)

THREE_MODEL_ROLES = {
    "架构师": {
        "model": "qwen3.5-plus",
        "focus": "方案设计 + 代码实现",
        "weight": 40,  # 主力模型，承担最多工作
        "provider": "dashscope"
    },
    "审核者": {
        "model": "glm-4.7",
        "focus": "审核校验 + 安全检查",
        "weight": 30,
        "provider": "dashscope"
    },
    "仲裁者": {
        "model": "kimi-k2.5",  # ✅ 长上下文 + 视觉理解
        "focus": "最终决策 + 质量把关",
        "weight": 30,
        "provider": "moonshot"
    },
}

# 子任务路由（3模型版）
TASK_ROUTING = {
    "设计": "qwen3.5-plus",
    "编码": "qwen3.5-plus",
    "审查": "glm-4.7",
    "测试": "glm-4.7",
    "决策": "MiniMax-M2.7-highspeed",  # 🆕 使用极速版
    "文档": "qwen3.5-plus",
    # 🆕 多模态任务路由
    "语音": "speech-2.8-hd",
    "视频": "Hailuo-2.3-Fast",
    "音乐": "Music-2.5",
    "图像": "image-01",
}

# 对抗轮次配置（适配2C2G）
ROUNDS_CONFIG = {
    "easy": {"rounds": 3, "delay": 2.0},
    "medium": {"rounds": 5, "delay": 3.0},
    "hard": {"rounds": 10, "delay": 5.0},
}

# 🆕 MiniMax Token Plan 多模态模型支持
MINIMAX_TOKEN_PLAN_MODELS = {
    # 文本模型
    "MiniMax-M2.7": {
        "type": "text",
        "speed": "standard",
        "quality": "highest",
        "api_endpoint": "chat/completions"
    },
    "MiniMax-M2.7-highspeed": {
        "type": "text",
        "speed": "fastest",
        "quality": "highest",
        "api_endpoint": "chat/completions"
    },
    "MiniMax-M2.5": {
        "type": "text",
        "speed": "standard",
        "quality": "high",
        "api_endpoint": "chat/completions"
    },
    # 语音模型
    "speech-2.8-hd": {
        "type": "tts",
        "quality": "hd",
        "api_endpoint": "text_to_speech"
    },
    "speech-2.6-hd": {
        "type": "tts",
        "quality": "hd",
        "api_endpoint": "text_to_speech"
    },
    # 视频模型
    "Hailuo-2.3-Fast": {
        "type": "video",
        "resolution": "768p",
        "duration": "6s",
        "api_endpoint": "video/generation"
    },
    "Hailuo-2.3": {
        "type": "video",
        "resolution": "768p",
        "duration": "6s",
        "api_endpoint": "video/generation"
    },
    # 音乐模型
    "Music-2.5": {
        "type": "music",
        "max_duration": "5min",
        "api_endpoint": "music/generation"
    },
    # 图像模型
    "image-01": {
        "type": "image",
        "api_endpoint": "image/generation"
    }
}

# ==================== 日志配置 ====================

def setup_logging():
    log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"adversarial_3model_{datetime.now().strftime('%Y%m%d')}.log")
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("Adversarial3Model")

logger = setup_logging()


# ==================== 数据类 ====================

@dataclass
class DebateResult:
    """对抗结果"""
    success: bool
    rounds: int
    final_decision: str
    all_opinions: List[Dict]
    tokens_used: int
    cost: float
    duration_seconds: float


# ==================== 3模型对抗引擎 ====================

class AdversarialEngine3Model:
    """
    3模型精简版对抗引擎
    
    适配 2C2G 资源限制
    """
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path or os.path.join(
            os.path.dirname(__file__), "..", "config", "model_keys.json"
        )
        self.models = THREE_MODEL_ROLES
        self.routing = TASK_ROUTING
        self.rounds_config = ROUNDS_CONFIG
        
        # 🆕 初始化真实API客户端
        try:
            self.api_client = ModelAPIClient(self.config_path)
            self.real_api_mode = True
            logger.info("✅ 真实API客户端初始化成功")
        except Exception as e:
            self.api_client = None
            self.real_api_mode = False
            logger.warning(f"⚠️ API客户端初始化失败: {e}，将使用模拟模式")
        
        # 统计
        self.total_calls = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        
        logger.info("3模型对抗引擎初始化完成")
        logger.info(f"模型配置: {list(self.models.keys())}")
        logger.info(f"运行模式: {'真实API' if self.real_api_mode else '模拟'}")
    
    def run_debate(self, topic: str, difficulty: str = "medium") -> DebateResult:
        """
        运行对抗辩论
        
        Args:
            topic: 辩论主题
            difficulty: 难度 (easy/medium/hard)
        
        Returns:
            DebateResult: 对抗结果
        """
        config = self.rounds_config.get(difficulty, self.rounds_config["medium"])
        rounds = config["rounds"]
        delay = config["delay"]
        
        logger.info("=" * 60)
        logger.info(f"🤖 3模型对抗辩论启动")
        logger.info(f"主题: {topic[:50]}...")
        logger.info(f"难度: {difficulty} | 轮次: {rounds}")
        logger.info("=" * 60)
        
        start_time = time.time()
        all_opinions = []
        
        # 轮流发言
        for round_num in range(1, rounds + 1):
            role_name = list(self.models.keys())[(round_num - 1) % 3]
            role_config = self.models[role_name]
            model = role_config["model"]
            
            logger.info(f"\n[轮{round_num}/{rounds}] {role_name}({model}) 发言...")
            
            # 🆕 真实API调用模式
            if self.real_api_mode and self.api_client:
                opinion = self._call_real_api(role_name, model, topic, role_config, round_num)
            else:
                # 模拟对抗（降级模式）
                opinion = {
                    "round": round_num,
                    "role": role_name,
                    "model": model,
                    "focus": role_config["focus"],
                    "content": f"[{role_name}观点] 关于'{topic[:30]}...'的分析...",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "mode": "simulated"
                }
            
            all_opinions.append(opinion)
            
            # 更新统计
            if opinion.get("tokens"):
                self.total_tokens += opinion.get("tokens", 0)
            if opinion.get("cost"):
                self.total_cost += opinion.get("cost", 0)
            
            # 延迟（适配API限制）
            if delay > 0 and round_num < rounds:
                time.sleep(delay)
        
        # 最终决策
        final_decision = self._make_final_decision(topic, all_opinions)
        
        duration = time.time() - start_time
        
        result = DebateResult(
            success=True,
            rounds=rounds,
            final_decision=final_decision,
            all_opinions=all_opinions,
            tokens_used=self.total_tokens,
            cost=self.total_cost,
            duration_seconds=duration
        )
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ 对抗辩论完成")
        logger.info(f"轮次: {rounds} | 耗时: {duration:.1f}秒")
        logger.info("=" * 60)
        
        return result
    
    def _make_final_decision(self, topic: str, opinions: List[Dict]) -> str:
        """仲裁者做最终决策"""
        logger.info("\n⚖️ 仲裁者做最终决策...")
        
        # 汇总各方观点
        summary = " | ".join([f"{o['role']}:{o['content'][:20]}" for o in opinions])
        
        decision = f"最终决策: 基于三方意见({summary})，建议采用以下方案..."
        
        return decision
    
    def _call_real_api(self, role_name: str, model: str, topic: str, role_config: Dict, round_num: int) -> Dict:
        """
        🆕 调用真实API
        
        Args:
            role_name: 角色名称
            model: 模型名称
            topic: 辩论主题
            role_config: 角色配置
            round_num: 轮次
        
        Returns:
            意见字典，包含真实API响应
        """
        start_time = time.time()
        
        # 构建角色专属提示词
        role_prompts = {
            "架构师": f"你是架构师，负责方案设计和技术决策。请针对以下主题给出你的专业分析：\n\n{topic}",
            "审核者": f"你是审核者，负责校验和风险评估。请审核以下内容并提出质疑或改进建议：\n\n{topic}",
            "仲裁者": f"你是仲裁者，负责最终决策。请综合各方意见，给出平衡的判断：\n\n{topic}"
        }
        
        system_prompt = role_prompts.get(role_name, f"你是{role_name}，请分析以下内容：\n\n{topic}")
        
        try:
            # 🆕 调用真实API
            response = self.api_client.call(
                model_name=model,
                messages=[{"role": "user", "content": topic}],
                system_prompt=system_prompt,
                max_tokens=1000,
                temperature=0.7,
                delay_seconds=0  # 不额外延迟，由上层控制
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            if response.success:
                # ✅ 真实API成功
                self.total_calls += 1
                
                logger.info(f"  ✅ API成功: tokens={response.total_tokens}, latency={response.latency_ms}ms")
                
                return {
                    "round": round_num,
                    "role": role_name,
                    "model": model,
                    "focus": role_config["focus"],
                    "content": response.content,
                    "tokens": response.total_tokens,
                    "cost": response.cost,
                    "latency_ms": response.latency_ms,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "mode": "real_api",
                    "success": True
                }
            else:
                # ❌ API失败，降级到模拟
                logger.warning(f"  ⚠️ API失败: {response.error}，降级到模拟")
                return {
                    "round": round_num,
                    "role": role_name,
                    "model": model,
                    "focus": role_config["focus"],
                    "content": f"[API调用失败] {response.error}",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "mode": "fallback",
                    "success": False,
                    "error": response.error
                }
                
        except Exception as e:
            # ❌ 异常，降级到模拟
            logger.error(f"  ❌ API异常: {e}")
            return {
                "round": round_num,
                "role": role_name,
                "model": model,
                "focus": role_config["focus"],
                "content": f"[API异常] {str(e)}",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "mode": "error",
                "success": False,
                "error": str(e)
            }
    
    def route_task(self, task_type: str) -> str:
        """路由子任务到最优模型"""
        return self.routing.get(task_type, "qwen3.5-plus")
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "total_calls": self.total_calls,
            "total_tokens": self.total_tokens,
            "total_cost": self.total_cost,
            "models": list(self.models.keys())
        }


# ==================== 整合框架 ====================

class TaskProcessor3Model:
    """
    3模型任务处理器
    
    整合: SkillScanner + Reviewer + 3ModelAdversarial
    """
    
    def __init__(self):
        from .skill_scanner import SkillScanner
        from .reviewer import Reviewer
        
        self.scanner = SkillScanner()
        self.reviewer = Reviewer()
        self.engine = AdversarialEngine3Model()
        
        logger.info("3模型任务处理器初始化完成")
    
    def process(self, task: str, difficulty: str = "medium") -> Dict:
        """
        处理任务
        
        流程:
        1. 自查现有Skill
        2. 3模型对抗
        3. 审核输出
        """
        logger.info("=" * 60)
        logger.info(f"🎯 任务处理器启动: {task[:50]}...")
        logger.info("=" * 60)
        
        # Step 1: 自查
        logger.info("\n[1/3] 自查现有Skill...")
        scan_result = self.scanner.scan_all()
        existing = self.scanner.check_existing(task.split()[0] if task.split() else "task")
        
        if existing:
            logger.info(f"✅ 找到现成Skill: {existing}")
            return {"source": "existing", "skill": existing}
        
        # Step 2: 对抗
        logger.info("\n[2/3] 3模型对抗辩论...")
        debate_result = self.engine.run_debate(task, difficulty)
        
        # Step 3: 审核
        logger.info("\n[3/3] 审核输出...")
        output = {
            "content": debate_result.final_decision,
            "opinions": debate_result.all_opinions
        }
        review_result = self.reviewer.review(task, output)
        
        return {
            "task": task,
            "difficulty": difficulty,
            "debate": debate_result,
            "review": review_result,
            "passed": review_result.passed
        }


# ==================== 主函数 ====================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🦫 3模型精简版对抗引擎")
    print("适配 2C2G 资源限制")
    print("=" * 60)
    
    engine = AdversarialEngine3Model()
    
    # 测试对抗
    result = engine.run_debate("如何设计一个高效的CNC报价系统？", "easy")
    
    print(f"\n✅ 对抗完成: {result.rounds}轮")
    print(f"耗时: {result.duration_seconds:.1f}秒")
    print(f"决策: {result.final_decision[:50]}...")
    
    print("\n" + "=" * 60)
    print("📋 3模型配置")
    print("=" * 60)
    for role, config in THREE_MODEL_ROLES.items():
        print(f"  {role}: {config['model']} ({config['focus']})")