#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🦫 MiniMax M2.7 独立客户端 - Token Plan专用

特点:
1. 独立于主系统model_api_client
2. 专用于Token Plan套餐
3. 支持M2.7和M2.7-highspeed
4. 包含用量查询功能
5. 支持5小时滚动窗口限流

作者: 海狸 🦫
日期: 2026-04-03
"""

import os
import json
import time
import logging
import requests
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from dataclasses import dataclass

# ==================== 配置 ====================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LOG_DIR = os.path.join(BASE_DIR, "logs")

# MiniMax API配置
MINIMAX_API_BASE = "https://www.minimaxi.com/v1"
MINIMAX_API_CHAT = f"{MINIMAX_API_BASE}/chat/completions"
MINIMAX_API_REMAINS = f"{MINIMAX_API_BASE}/api/openplatform/coding_plan/remains"

# 支持的模型
SUPPORTED_MODELS = {
    "M2.7": {
        "name": "MiniMax-M2.7",
        "type": "text",
        "description": "标准文本模型",
        "limit_type": "5h_rolling"
    },
    "M2.7-highspeed": {
        "name": "MiniMax-M2.7-highspeed",
        "type": "text",
        "description": "极速文本模型（速度更快）",
        "limit_type": "5h_rolling"
    },
    "M2.5": {
        "name": "MiniMax-M2.5",
        "type": "text",
        "description": "旧版文本模型",
        "limit_type": "5h_rolling"
    },
    "TTS-HD": {
        "name": "speech-2.8-hd",
        "type": "tts",
        "description": "高清语音合成",
        "limit_type": "daily"
    },
    "Video": {
        "name": "Hailuo-2.3",
        "type": "video",
        "description": "768P 6秒视频",
        "limit_type": "daily"
    },
    "Music": {
        "name": "Music-2.5",
        "type": "music",
        "description": "最长5分钟音乐",
        "limit_type": "daily"
    },
    "Image": {
        "name": "image-01",
        "type": "image",
        "description": "图像生成",
        "limit_type": "daily"
    }
}

# ==================== 数据类 ====================

@dataclass
class MiniMaxResponse:
    """MiniMax API响应"""
    success: bool
    model: str
    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int
    timestamp: str
    error: Optional[str] = None
    raw_response: Optional[Dict] = None

@dataclass
class UsageInfo:
    """用量信息"""
    text_requests_used: int
    text_requests_limit: int
    text_requests_remaining: int
    tts_daily_used: int
    tts_daily_limit: int
    video_daily_used: int
    video_daily_limit: int
    image_daily_used: int
    image_daily_limit: int
    music_daily_used: int
    music_daily_limit: int
    reset_time: str

# ==================== 主类 ====================

class MiniMaxM27Client:
    """
    MiniMax M2.7 客户端 - Token Plan专用
    
    使用方式:
    ```python
    client = MiniMaxM27Client(api_key="your-api-key")
    response = client.chat("你好")
    print(response.content)
    ```
    """
    
    def __init__(self, api_key: str = None, config_path: str = None):
        """初始化"""
        self.api_key = api_key or self._load_api_key(config_path)
        self.model = "MiniMax-M2.7"  # 默认模型
        self.highspeed = False  # 是否使用极速版
        
        self._setup_logging()
        self._validate_api_key()
        
        # 统计
        self.total_calls = 0
        self.successful_calls = 0
        self.failed_calls = 0
        self.total_tokens = 0
        self.call_history: List[Dict] = []
        
        self.logger.info(f"MiniMax M2.7 客户端初始化完成")
        self.logger.info(f"API Key: {self.api_key[:20]}...")
    
    def _setup_logging(self):
        """配置日志"""
        os.makedirs(LOG_DIR, exist_ok=True)
        log_file = os.path.join(LOG_DIR, f"minimax_m27_{datetime.now().strftime('%Y%m%d')}.log")
        
        self.logger = logging.getLogger("MiniMaxM27")
        if not self.logger.handlers:
            handler = logging.FileHandler(log_file, encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
    
    def _load_api_key(self, config_path: str = None) -> str:
        """从配置文件加载API Key"""
        config_path = config_path or os.path.join(CONFIG_DIR, "minimax_token_plan.json")
        
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get("api_key", "")
        
        raise ValueError(f"API Key未配置，请创建 {config_path}")
    
    def _validate_api_key(self):
        """验证API Key格式"""
        if not self.api_key:
            raise ValueError("API Key不能为空")
        
        if not self.api_key.startswith("sk-cp-"):
            self.logger.warning("API Key格式可能不正确，Token Plan Key应以 sk-cp- 开头")
    
    def set_model(self, model: str, highspeed: bool = False):
        """设置模型
        
        Args:
            model: 模型名称 ("M2.7", "M2.5")
            highspeed: 是否使用极速版
        """
        if model not in ["M2.7", "M2.5"]:
            raise ValueError(f"不支持的模型: {model}")
        
        self.model = f"MiniMax-{model}"
        if highspeed:
            self.model += "-highspeed"
            self.highspeed = True
        
        self.logger.info(f"切换模型: {self.model}")
    
    def chat(self, 
             message: str, 
             system_prompt: str = "You are a helpful assistant.",
             max_tokens: int = 1000,
             temperature: float = 0.7) -> MiniMaxResponse:
        """发送聊天请求
        
        Args:
            message: 用户消息
            system_prompt: 系统提示词
            max_tokens: 最大输出token
            temperature: 温度参数
        
        Returns:
            MiniMaxResponse: 响应结果
        """
        start_time = time.time()
        timestamp = datetime.now().isoformat()
        
        try:
            # 构建请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message}
                ],
                "max_tokens": max_tokens,
                "temperature": temperature
            }
            
            # 发送请求
            self.logger.info(f"发送请求: model={self.model}, message={message[:50]}...")
            response = requests.post(
                MINIMAX_API_CHAT,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            # 解析响应
            if response.status_code == 200:
                data = response.json()
                
                # 解析内容
                choices = data.get("choices", [])
                content = choices[0].get("message", {}).get("content", "") if choices else ""
                
                # 解析token
                usage = data.get("usage", {})
                prompt_tokens = usage.get("prompt_tokens", 0)
                completion_tokens = usage.get("completion_tokens", 0)
                total_tokens = usage.get("total_tokens", 0)
                
                # 更新统计
                self.total_calls += 1
                self.successful_calls += 1
                self.total_tokens += total_tokens
                
                # 记录历史
                self.call_history.append({
                    "timestamp": timestamp,
                    "model": self.model,
                    "message": message[:100],
                    "latency_ms": latency_ms,
                    "tokens": total_tokens,
                    "success": True
                })
                
                self.logger.info(f"请求成功: tokens={total_tokens}, latency={latency_ms}ms")
                
                return MiniMaxResponse(
                    success=True,
                    model=self.model,
                    content=content,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                    timestamp=timestamp,
                    raw_response=data
                )
            
            else:
                # 请求失败
                error_msg = response.text
                self.total_calls += 1
                self.failed_calls += 1
                
                self.logger.error(f"请求失败: status={response.status_code}, error={error_msg}")
                
                return MiniMaxResponse(
                    success=False,
                    model=self.model,
                    content="",
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    latency_ms=latency_ms,
                    timestamp=timestamp,
                    error=error_msg
                )
        
        except Exception as e:
            # 异常处理
            latency_ms = int((time.time() - start_time) * 1000)
            self.total_calls += 1
            self.failed_calls += 1
            
            self.logger.error(f"请求异常: {str(e)}")
            
            return MiniMaxResponse(
                success=False,
                model=self.model,
                content="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                timestamp=timestamp,
                error=str(e)
            )
    
    def get_usage(self) -> UsageInfo:
        """查询用量
        
        Returns:
            UsageInfo: 用量信息
        """
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            response = requests.get(
                MINIMAX_API_REMAINS,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                
                return UsageInfo(
                    text_requests_used=data.get("text_requests_used", 0),
                    text_requests_limit=data.get("text_requests_limit", 0),
                    text_requests_remaining=data.get("text_requests_remaining", 0),
                    tts_daily_used=data.get("tts_daily_used", 0),
                    tts_daily_limit=data.get("tts_daily_limit", 0),
                    video_daily_used=data.get("video_daily_used", 0),
                    video_daily_limit=data.get("video_daily_limit", 0),
                    image_daily_used=data.get("image_daily_used", 0),
                    image_daily_limit=data.get("image_daily_limit", 0),
                    music_daily_used=data.get("music_daily_used", 0),
                    music_daily_limit=data.get("music_daily_limit", 0),
                    reset_time=data.get("reset_time", "")
                )
            
            else:
                self.logger.error(f"查询用量失败: {response.text}")
                return None
        
        except Exception as e:
            self.logger.error(f"查询用量异常: {str(e)}")
            return None
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "total_calls": self.total_calls,
            "successful_calls": self.successful_calls,
            "failed_calls": self.failed_calls,
            "success_rate": self.successful_calls / self.total_calls if self.total_calls > 0 else 0,
            "total_tokens": self.total_tokens,
            "model": self.model,
            "highspeed": self.highspeed
        }


# ==================== 便捷函数 ====================

_client_instance: Optional[MiniMaxM27Client] = None

def get_client(api_key: str = None) -> MiniMaxM27Client:
    """获取单例客户端"""
    global _client_instance
    if _client_instance is None:
        _client_instance = MiniMaxM27Client(api_key)
    return _client_instance

def chat(message: str, **kwargs) -> MiniMaxResponse:
    """便捷聊天函数"""
    client = get_client()
    return client.chat(message, **kwargs)

def get_usage() -> UsageInfo:
    """便捷用量查询"""
    client = get_client()
    return client.get_usage()


# ==================== 测试 ====================

def test_client(api_key: str):
    """测试客户端"""
    print("\n" + "=" * 60)
    print("MiniMax M2.7 客户端测试")
    print("=" * 60)
    
    # 初始化
    client = MiniMaxM27Client(api_key)
    
    # 测试聊天
    print("\n1. 测试聊天...")
    response = client.chat("你好，请介绍一下你自己")
    
    if response.success:
        print(f"✅ 成功")
        print(f"模型: {response.model}")
        print(f"回复: {response.content[:100]}...")
        print(f"Token: {response.total_tokens}")
        print(f"延迟: {response.latency_ms}ms")
    else:
        print(f"❌ 失败: {response.error}")
    
    # 测试用量查询
    print("\n2. 测试用量查询...")
    usage = client.get_usage()
    
    if usage:
        print(f"✅ 查询成功")
        print(f"文本请求: {usage.text_requests_used}/{usage.text_requests_limit}")
        print(f"剩余: {usage.text_requests_remaining}")
    else:
        print("❌ 查询失败")
    
    # 统计信息
    print("\n3. 统计信息...")
    stats = client.get_stats()
    print(f"总调用: {stats['total_calls']}")
    print(f"成功率: {stats['success_rate']*100:.1f}%")
    print(f"总Token: {stats['total_tokens']}")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    # 从环境变量或命令行获取API Key
    import sys
    api_key = os.environ.get("MINIMAX_API_KEY") or (sys.argv[1] if len(sys.argv) > 1 else None)
    
    if api_key:
        test_client(api_key)
    else:
        print("用法: python minimax_m27_client.py <API_KEY>")
        print("或设置环境变量: export MINIMAX_API_KEY=your-key")