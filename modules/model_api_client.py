#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🦫 OpenClaw CNC报价系统 - 多模型 API 调用模块

支持阿里云百炼多模型调用，兼容 OpenAI 接口协议
真实 API 调用 + Token 统计 + 费用追踪

教训来源: 血泪教训学习 (API Key嵌套结构)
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
import requests

# ==================== 配置 ====================

# 使用相对路径，避免硬编码
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "model_keys.json")
LOG_PATH = os.path.join(BASE_DIR, "logs")
STATS_PATH = os.path.join(BASE_DIR, "stats")

# ==================== 数据类 ====================

@dataclass
class ModelConfig:
    """模型配置"""
    name: str
    api_key: str
    brand: str
    provider: str
    capabilities: List[str]
    max_tokens: int
    temperature: float
    context_window: int
    price_per_1k_tokens: float
    use_case: List[str]

@dataclass
class APIResponse:
    """API 响应"""
    success: bool
    model: str
    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost: float
    latency_ms: int
    timestamp: str
    error: Optional[str] = None
    raw_response: Optional[Dict] = None

# ==================== 模型调用器 ====================

class ModelAPIClient:
    """多模型 API 调用客户端
    
    ⚠️ 血泪教训: API Key 在嵌套JSON中，必须正确解析！
    """
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path or CONFIG_PATH
        
        # ⚠️ 必须先设置日志，再使用self.logger
        self._setup_logging()
        
        # 然后再加载配置
        self.config = self._load_config()
        self.models = self._parse_models()
        
        self.logger.info(f"配置加载: {self.config_path}")
        self.logger.info(f"模型数量: {len(self.models)}")
        
        # 统计
        self.total_calls = 0
        self.successful_calls = 0
        self.failed_calls = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        self.calls_by_model = {}
    
    def _setup_logging(self):
        """配置日志"""
        os.makedirs(LOG_PATH, exist_ok=True)
        log_file = os.path.join(LOG_PATH, f"model_api_{datetime.now().strftime('%Y%m%d')}.log")
        
        self.logger = logging.getLogger("ModelAPI")
        if not self.logger.handlers:
            handler = logging.FileHandler(log_file, encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
    
    def _load_config(self) -> Dict:
        """加载配置"""
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # ⚠️ 血泪教训: 先打印结构确认！
        self.logger.info(f"配置顶层keys: {list(config.keys())}")
        
        return config
    
    def _parse_models(self) -> Dict[str, ModelConfig]:
        """解析模型配置 - ⚠️ 血泪教训: 嵌套结构正确解析！"""
        models = {}
        
        # ✅ 正确写法: 嵌套循环获取
        for brand_name, brand_data in self.config.get("models", {}).items():
            brand = brand_data.get("brand", brand_name)
            provider = brand_data.get("provider", "unknown")
            
            for model_data in brand_data.get("models", []):
                model_config = ModelConfig(
                    name=model_data.get("name"),
                    api_key=model_data.get("api_key", ""),
                    brand=brand,
                    provider=provider,
                    capabilities=model_data.get("capabilities", []),
                    max_tokens=model_data.get("max_tokens", 4096),
                    temperature=model_data.get("temperature", 0.7),
                    context_window=model_data.get("context_window", 8192),
                    price_per_1k_tokens=model_data.get("price_per_1k_tokens", 0.004),
                    use_case=model_data.get("use_case", [])
                )
                models[model_config.name] = model_config
        
        self.logger.info(f"解析到 {len(models)} 个模型")
        return models
    
    def get_model(self, model_name: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        return self.models.get(model_name)
    
    def get_model_for_role(self, role: str) -> Optional[ModelConfig]:
        """根据角色获取推荐模型"""
        mapping = {
            "架构师": "qwen3.5-plus",
            "工程师": "qwen3-coder-next",
            "测试师": "qwen3-coder-plus",
            "安全官": "kimi-k2.5",
            "仲裁者": "MiniMax-M2.5",
            "性能专家": "qwen3-max-2026-01-23",
            "UX专家": "MiniMax-M2.5",
            "DevOps": "qwen3-coder-plus",
            "数据专家": "glm-4.7",
            "产品专家": "qwen3.5-plus"
        }
        
        model_name = mapping.get(role, "qwen3.5-plus")
        return self.get_model(model_name)
    
    def test_api_key(self, model_name: str = "qwen3.5-plus") -> bool:
        """⚠️ 血泪教训: 先测试API Key是否有效！"""
        self.logger.info(f"测试 API Key: {model_name}")
        
        response = self.call(
            model_name=model_name,
            messages=[{"role": "user", "content": "你好"}],
            system_prompt="你是助手，请简短回复",
            delay_seconds=0
        )
        
        if response.success:
            self.logger.info(f"✅ API Key 有效: {model_name}")
            return True
        else:
            self.logger.error(f"❌ API Key 无效: {model_name} - {response.error}")
            return False
    
    def call(self, 
             model_name: str,
             messages: List[Dict],
             system_prompt: Optional[str] = None,
             max_tokens: Optional[int] = None,
             temperature: Optional[float] = None,
             delay_seconds: float = 3.0,
             retry_count: int = 0) -> APIResponse:
        """
        调用模型 API
        
        Args:
            model_name: 模型名称
            messages: 消息列表 [{"role": "user", "content": "..."}]
            system_prompt: 系统提示
            max_tokens: 最大 token 数
            temperature: 温度
            delay_seconds: 调用前延迟
            retry_count: 重试次数
        
        Returns:
            APIResponse: API 响应
        """
        # 延迟
        if delay_seconds > 0:
            time.sleep(delay_seconds)
        
        # 获取模型配置
        model_config = self.get_model(model_name)
        if not model_config:
            return APIResponse(
                success=False,
                model=model_name,
                content="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                cost=0.0,
                latency_ms=0,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                error=f"模型不存在: {model_name}"
            )
        
        # ⚠️ 血泪教训: 检查 API Key 是否存在
        if not model_config.api_key:
            return APIResponse(
                success=False,
                model=model_name,
                content="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                cost=0.0,
                latency_ms=0,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                error=f"API Key 为空，请检查配置文件嵌套结构"
            )
        
        # 构建请求 - 使用 Coding Plan 专属 Base URL
        base_url = self.config.get("base_urls", {}).get("openai_compatible", 
                      "https://coding.dashscope.aliyuncs.com/v1")
        
        headers = {
            "Authorization": f"Bearer {model_config.api_key}",
            "Content-Type": "application/json",
            "X-DashScope-WorkSpace": "coding-plan"
        }
        
        # 构建消息
        api_messages = []
        if system_prompt:
            api_messages.append({"role": "system", "content": system_prompt})
        api_messages.extend(messages)
        
        # 请求体
        payload = {
            "model": model_name,
            "messages": api_messages,
            "max_tokens": max_tokens or model_config.max_tokens,
            "temperature": temperature or model_config.temperature,
            "stream": False
        }
        
        start_time = time.time()
        
        try:
            # 发送请求
            self.logger.info(f"调用 {model_name}: {len(messages)} 条消息")
            response = requests.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=120
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            # 解析响应
            if response.status_code == 200:
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                usage = result.get("usage", {})
                prompt_tokens = usage.get("prompt_tokens", 0)
                completion_tokens = usage.get("completion_tokens", 0)
                total_tokens = usage.get("total_tokens", 0)
                
                # 计算费用
                cost = (total_tokens / 1000) * model_config.price_per_1k_tokens
                
                # 更新统计
                self._update_stats(model_name, True, total_tokens, cost, latency_ms)
                
                self.logger.info(f"✓ {model_name} 成功 | Token: {total_tokens} | 费用: ¥{cost:.4f} | 延迟: {latency_ms}ms")
                
                return APIResponse(
                    success=True,
                    model=model_name,
                    content=content,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cost=cost,
                    latency_ms=latency_ms,
                    timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    raw_response=result
                )
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                self.logger.error(f"✗ {model_name} 失败: {error_msg}")
                
                # 重试
                if retry_count < 3:
                    self.logger.info(f"重试 {retry_count + 1}/3")
                    time.sleep(5)
                    return self.call(
                        model_name=model_name,
                        messages=messages,
                        system_prompt=system_prompt,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        delay_seconds=0,
                        retry_count=retry_count + 1
                    )
                
                self._update_stats(model_name, False, 0, 0, latency_ms)
                
                return APIResponse(
                    success=False,
                    model=model_name,
                    content="",
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    cost=0.0,
                    latency_ms=latency_ms,
                    timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    error=error_msg
                )
        
        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            error_msg = f"异常: {str(e)}"
            self.logger.error(f"✗ {model_name} 异常: {error_msg}")
            
            # 重试
            if retry_count < 3:
                self.logger.info(f"重试 {retry_count + 1}/3")
                time.sleep(5)
                return self.call(
                    model_name=model_name,
                    messages=messages,
                    system_prompt=system_prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    delay_seconds=0,
                    retry_count=retry_count + 1
                )
            
            self._update_stats(model_name, False, 0, 0, latency_ms)
            
            return APIResponse(
                success=False,
                model=model_name,
                content="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                cost=0.0,
                latency_ms=latency_ms,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                error=error_msg
            )
    
    def _update_stats(self, model_name: str, success: bool, tokens: int, cost: float, latency_ms: int):
        """更新统计"""
        self.total_calls += 1
        
        if success:
            self.successful_calls += 1
        else:
            self.failed_calls += 1
        
        self.total_tokens += tokens
        self.total_cost += cost
        
        if model_name not in self.calls_by_model:
            self.calls_by_model[model_name] = 0
        self.calls_by_model[model_name] += 1
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "total_calls": self.total_calls,
            "successful_calls": self.successful_calls,
            "failed_calls": self.failed_calls,
            "success_rate": self.successful_calls / max(1, self.total_calls),
            "total_tokens": self.total_tokens,
            "total_cost": self.total_cost,
            "avg_latency_ms": sum(self.calls_by_model.values()) / max(1, self.total_calls),
            "calls_by_model": self.calls_by_model
        }
    
    def list_models(self) -> List[Dict]:
        """列出所有可用模型"""
        return [
            {
                "name": config.name,
                "brand": config.brand,
                "capabilities": config.capabilities,
                "use_case": config.use_case,
                "price_per_1k": config.price_per_1k_tokens
            }
            for config in self.models.values()
        ]


# ==================== 便捷函数 ====================

def quick_call(model_name: str, prompt: str, system_prompt: str = "", delay: float = 3.0) -> str:
    """快速调用模型"""
    client = ModelAPIClient()
    response = client.call(
        model_name=model_name,
        messages=[{"role": "user", "content": prompt}],
        system_prompt=system_prompt,
        delay_seconds=delay
    )
    
    if response.success:
        return response.content
    else:
        raise Exception(f"API 调用失败: {response.error}")


# ==================== 主函数 ====================

if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("🦫 多模型 API 调用模块 - 测试")
    print("=" * 70)
    
    # 创建客户端
    client = ModelAPIClient()
    
    # 列出模型
    print("\n📋 可用模型:")
    for model in client.list_models():
        print(f"  - {model['name']} ({model['brand']})")
    
    # ⚠️ 血泪教训: 先测试 API Key
    print("\n🔍 测试 API Key...")
    if client.test_api_key("qwen3.5-plus"):
        print("✅ API Key 有效")
    else:
        print("❌ API Key 无效，请检查配置")
    
    print("\n" + "=" * 70 + "\n")