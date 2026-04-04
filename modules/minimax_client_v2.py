#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MiniMax API 客户端 - Ultra套餐
支持文本、语音、视频、音乐、图像生成

时间: 2026-04-03
"""

import requests
import json
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging

# 配置
MINIMAX_API_KEY = "sk-cp-cfzrvBtQDaD3QmX1qTa3O8b9lVbqO29j-s5c2ubTRESdg2tON0Zx7b3auo6_Fpc2bVTdSOYjF3NWdNIMga0kj-qYwzbr9WVNfq9JV6X7pYV45BBaO-9mZgk"
MINIMAX_BASE_URL = "https://api.minimax.chat/v1"

# 可用模型
TEXT_MODELS = ["MiniMax-M2.7", "MiniMax-M2.7-highspeed", "MiniMax-M2.5", "MiniMax-M2.5-highspeed"]
SPEECH_MODELS = ["speech-2.8-hd", "speech-2.6-hd"]
VIDEO_MODELS = ["Hailuo-2.3-Fast", "Hailuo-2.3"]
MUSIC_MODELS = ["Music-2.5"]
IMAGE_MODELS = ["image-01"]

# 日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MiniMax")

@dataclass
class MiniMaxResponse:
    success: bool
    content: str
    model: str
    tokens: int
    latency_ms: int
    request_id: str
    error: Optional[str] = None

class MiniMaxClient:
    """MiniMax API 客户端"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or MINIMAX_API_KEY
        self.base_url = MINIMAX_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        logger.info("MiniMax 客户端初始化完成")
        logger.info(f"可用文本模型: {TEXT_MODELS}")
    
    def chat(self, 
             messages: List[Dict], 
             model: str = "MiniMax-M2.7-highspeed",
             temperature: float = 0.7,
             max_tokens: int = 2000) -> MiniMaxResponse:
        """
        文本对话
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            model: 模型名称
            temperature: 温度
            max_tokens: 最大token数
        
        Returns:
            MiniMaxResponse
        """
        if model not in TEXT_MODELS:
            return MiniMaxResponse(
                success=False,
                content="",
                model=model,
                tokens=0,
                latency_ms=0,
                request_id="",
                error=f"模型不可用: {model}"
            )
        
        start_time = time.time()
        
        try:
            url = f"{self.base_url}/chat/completions"
            payload = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            
            logger.info(f"调用 {model}: {len(messages)} 条消息")
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            if response.status_code == 200:
                data = response.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                tokens = data.get("usage", {}).get("total_tokens", 0)
                request_id = data.get("id", "")
                
                logger.info(f"✅ 成功: tokens={tokens}, latency={latency_ms}ms")
                
                return MiniMaxResponse(
                    success=True,
                    content=content,
                    model=model,
                    tokens=tokens,
                    latency_ms=latency_ms,
                    request_id=request_id
                )
            else:
                error_msg = f"HTTP {response.status_code}: {response.text[:200]}"
                logger.error(f"❌ 失败: {error_msg}")
                
                return MiniMaxResponse(
                    success=False,
                    content="",
                    model=model,
                    tokens=0,
                    latency_ms=latency_ms,
                    request_id="",
                    error=error_msg
                )
                
        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            logger.error(f"❌ 异常: {e}")
            
            return MiniMaxResponse(
                success=False,
                content="",
                model=model,
                tokens=0,
                latency_ms=latency_ms,
                request_id="",
                error=str(e)
            )
    
    def test_connection(self) -> bool:
        """测试API连接"""
        logger.info("测试MiniMax API连接...")
        
        # 按优先级测试模型
        models_to_test = ["MiniMax-M2.5", "MiniMax-M2.7", "MiniMax-M2.5-highspeed", "MiniMax-M2.7-highspeed"]
        
        for model in models_to_test:
            logger.info(f"尝试模型: {model}")
            response = self.chat(
                messages=[{"role": "user", "content": "你好，请简短回复"}],
                model=model,
                max_tokens=50
            )
            
            if response.success:
                logger.info(f"✅ API测试成功: {model}")
                self.working_model = model
                return True
            else:
                logger.warning(f"⚠️ {model} 不可用: {response.error[:100]}")
        
        return False


# 测试
if __name__ == "__main__":
    client = MiniMaxClient()
    
    print("=" * 60)
    print("MiniMax API 测试")
    print("=" * 60)
    
    # 测试连接
    if client.test_connection():
        print("\n✅ MiniMax API 可用！")
        
        # 测试对话
        print("\n测试多轮对话...")
        response = client.chat(
            messages=[
                {"role": "user", "content": "请用一句话介绍你自己"}
            ],
            model="MiniMax-M2.7-highspeed"
        )
        
        print(f"\n回复: {response.content}")
        print(f"Tokens: {response.tokens}")
        print(f"延迟: {response.latency_ms}ms")
    else:
        print("\n❌ MiniMax API 不可用")