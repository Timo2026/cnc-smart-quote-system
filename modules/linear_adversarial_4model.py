#!/usr/bin/env python3
"""
🦫 OpenClaw CNC报价系统 - 4模型线性对抗引擎

解决方案: 线性排列 + 缓存文件 + 延迟切换 + 收敛度加强

流程:
1. 第一个模型说完 → 记录回复 → 延迟5秒
2. 切第二个模型 → 记录回复 → 延迟5秒
3. 切第三个模型 → 记录回复 → 延迟8秒
4. 汇总三个模型回复 → 延迟5秒
5. 切第四个模型（审核者）→ 找共同点 → 整理输出 → 加强收敛度

作者: 海狸 🦫
日期: 2026-04-04
"""

import json
import time
import os
import requests
from datetime import datetime
from typing import Dict, List

# ==================== 配置 ====================

CONFIG_PATH = "/home/admin/.openclaw/workspace/cnc_quote_system/config/model_keys.json"
CACHE_DIR = "/home/admin/.openclaw/workspace/data/debate_cache"

# 4模型配置（线性排列）
LINEAR_MODEL_CHAIN = [
    {
        "序号": 1,
        "模型": "qwen3.5-plus",
        "角色": "架构师",
        "职责": "方案设计",
        "延迟": 5
    },
    {
        "序号": 2,
        "模型": "glm-4.7",
        "角色": "审核者",
        "职责": "校验审核",
        "延迟": 5
    },
    {
        "序号": 3,
        "模型": "kimi-k2.5",
        "角色": "仲裁者",
        "职责": "决策把关",
        "延迟": 8
    },
    {
        "序号": 4,
        "模型": "qwen3.5-plus",
        "角色": "收敛者",
        "职责": "找出共同点，整理输出，加强收敛度",
        "延迟": 0
    }
]

# ==================== API调用器 ====================

class LinearAPICaller:
    """线性API调用器"""
    
    def __init__(self):
        self.config = self._load_config()
        self.api_key = self.config.get("api_key", "")
        # ✅ 修正：Coding Plan专用端点（感谢用户指导）
        # 测试结果：第三个端点成功！
        self.base_urls = [
            "https://coding.dashscope.aliyuncs.com/v1/chat/completions",  # ✅ 正确！
            "https://coding-intl.dashscope.aliyuncs.com/v1/chat/completions",
            "https://coding.dashscope.aliyuncs.com/apps/anthropic/v1/chat/completions"
        ]
        self.base_url = self.base_urls[0]  # 使用验证成功的端点
        
        # 创建缓存目录
        os.makedirs(CACHE_DIR, exist_ok=True)
        
        print(f"✅ 配置加载成功")
        print(f"API Key长度: {len(self.api_key)}")
        print(f"缓存目录: {CACHE_DIR}")
    
    def _load_config(self):
        """加载配置"""
        with open(CONFIG_PATH) as f:
            return json.load(f)
    
    def call_model(self, model_name: str, prompt: str, role: str) -> Dict:
        """调用单个模型（带超时重试）"""
        
        print(f"\n[{role}] {model_name} 发言...")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 2000
        }
        
        # ✅ 增加超时到120秒，尝试多个端点
        for base_url in self.base_urls:
            try:
                start = time.time()
                resp = requests.post(base_url, headers=headers, json=data, timeout=120)
                latency = int((time.time() - start) * 1000)
                
                if resp.status_code == 200:
                    result = resp.json()
                    content = result["choices"][0]["message"]["content"]
                    tokens = result.get("usage", {}).get("total_tokens", 0)
                    
                    print(f"  ✅ 成功: tokens={tokens}, latency={latency}ms")
                    print(f"  端点: {base_url}")
                    print(f"  内容摘要: {content[:100]}...")
                    
                    return {
                        "success": True,
                        "model": model_name,
                        "role": role,
                        "content": content,
                        "tokens": tokens,
                        "latency_ms": latency,
                        "endpoint": base_url,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
                elif resp.status_code == 404:
                    print(f"  ⚠️ 404错误，尝试下一个端点...")
                    continue
                else:
                    print(f"  ❌ 失败: {resp.status_code} - {resp.text[:100]}")
                    return {
                        "success": False,
                        "model": model_name,
                        "role": role,
                        "error": resp.text,
                        "status_code": resp.status_code,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
            except requests.exceptions.Timeout:
                print(f"  ⚠️ 超时（120秒），尝试下一个端点...")
                continue
            except Exception as e:
                print(f"  ❌ 异常: {str(e)}")
                return {
                    "success": False,
                    "model": model_name,
                    "role": role,
                    "error": str(e),
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
        
        # 所有端点都失败
        return {
            "success": False,
            "model": model_name,
            "role": role,
            "error": "所有端点均失败",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    
    def save_cache(self, seq: int, role: str, response: Dict):
        """保存缓存文件"""
        cache_file = os.path.join(CACHE_DIR, f"model_{seq}_{role}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        with open(cache_file, "w") as f:
            json.dump(response, f, ensure_ascii=False, indent=2)
        
        print(f"  缓存已保存: {cache_file}")
        return cache_file

# ==================== 线性对抗流程 ====================

class LinearAdversarialEngine:
    """4模型线性对抗引擎"""
    
    def __init__(self):
        self.caller = LinearAPICaller()
        self.responses = []
        self.cache_files = []
    
    def run_linear_debate(self, topic: str) -> Dict:
        """运行线性对抗辩论"""
        
        print("=" * 60)
        print("🤖 4模型线性对抗引擎启动")
        print(f"主题: {topic[:50]}...")
        print("=" * 60)
        
        start_time = time.time()
        
        # Step 1-3: 前三个模型依次发言
        for i in range(3):
            model_config = LINEAR_MODEL_CHAIN[i]
            
            # 构建专属提示词
            role_prompt = self._build_role_prompt(model_config, topic, self.responses)
            
            # 调用模型
            response = self.caller.call_model(
                model_config["模型"],
                role_prompt,
                model_config["角色"]
            )
            
            # 保存响应
            self.responses.append(response)
            
            # 保存缓存
            if response["success"]:
                cache_file = self.caller.save_cache(i+1, model_config["角色"], response)
                self.cache_files.append(cache_file)
            
            # 延迟（模仿手动切换）
            delay = model_config["延迟"]
            if delay > 0 and i < 2:  # 前两个模型后延迟
                print(f"  延迟 {delay} 秒...")
                time.sleep(delay)
        
        # Step 4: 汇总三个模型回复
        print("\n" + "=" * 60)
        print("📊 汇总前三个模型回复")
        print("=" * 60)
        
        summary = self._summarize_responses()
        
        # 延迟5秒
        print("  延迟 5 秒...")
        time.sleep(5)
        
        # Step 5: 第四个模型（收敛者）
        print("\n" + "=" * 60)
        print("🎯 第四个模型（收敛者）发言")
        print("=" * 60)
        
        converger_config = LINEAR_MODEL_CHAIN[3]
        converger_prompt = self._build_converger_prompt(topic, summary)
        
        converger_response = self.caller.call_model(
            converger_config["模型"],
            converger_prompt,
            converger_config["角色"]
        )
        
        self.responses.append(converger_response)
        
        if converger_response["success"]:
            cache_file = self.caller.save_cache(4, "收敛者", converger_response)
            self.cache_files.append(cache_file)
        
        duration = time.time() - start_time
        
        # 最终输出
        result = {
            "success": True,
            "topic": topic,
            "responses": self.responses,
            "cache_files": self.cache_files,
            "final_output": converger_response.get("content", ""),
            "duration_seconds": duration
        }
        
        print("\n" + "=" * 60)
        print("✅ 线性对抗完成")
        print(f"耗时: {duration:.1f}秒")
        print("=" * 60)
        
        return result
    
    def _build_role_prompt(self, model_config: Dict, topic: str, prev_responses: List) -> str:
        """构建角色专属提示词"""
        
        role = model_config["角色"]
        duty = model_config["职责"]
        
        # 基础提示
        prompt = f"你是{role}，负责{duty}。\n\n主题: {topic}\n\n"
        
        # 如果有前序回复，加入参考
        if prev_responses:
            prompt += "前序模型回复:\n"
            for i, resp in enumerate(prev_responses):
                if resp["success"]:
                    prompt += f"[{resp['role']}]: {resp['content'][:200]}...\n\n"
            prompt += "请基于以上内容，给出你的专业分析。"
        
        return prompt
    
    def _summarize_responses(self) -> str:
        """汇总前三个模型回复"""
        
        summary = "前三个模型回复汇总:\n\n"
        
        for i, resp in enumerate(self.responses[:3]):
            role = resp.get("role", "未知")
            model = resp.get("model", "未知")
            if resp.get("success"):
                summary += f"【{role}({model})】:\n"
                content = resp.get("content", "")
                summary += f"{content[:300]}...\n\n"
            else:
                error = resp.get("error", "未知错误")
                summary += f"【{role}】: 调用失败 - {error}\n\n"
        
        return summary
    
    def _build_converger_prompt(self, topic: str, summary: str) -> str:
        """构建收敛者提示词"""
        
        prompt = f"""你是收敛者，负责找出共同点，整理输出，加强收敛度。

主题: {topic}

{summary}

任务:
1. 找出三个模型回复的共同点
2. 整理成统一结论
3. 加强收敛度（确保结论一致性）

请输出最终结论（JSON格式）:
- 共同点: 列出共同观点
- 分歧点: 列出分歧
- 最终结论: 统一结论
- 收敛度: 评分0-1
"""
        
        return prompt

# ==================== 测试运行 ====================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🦫 4模型线性对抗引擎测试")
    print("=" * 60)
    
    engine = LinearAdversarialEngine()
    
    # 测试主题
    test_topic = "分析CNC智能报价系统的获奖概率"
    
    result = engine.run_linear_debate(test_topic)
    
    # 保存最终结果
    final_file = os.path.join(CACHE_DIR, f"final_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    with open(final_file, "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ 最终结果已保存: {final_file}")