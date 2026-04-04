#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
主系统路由 - CNC报价优先，其他正常处理

流程：
1. 用户输入 → 正则匹配
2. 匹配到CNC关键词 → 调用报价系统
3. 未匹配 → 返回None（交给其他处理器）

版本: v1.0
作者: 海狸 🦫
"""

import re
import os
import sys
import logging
from typing import Dict, Optional, Callable

# 添加集成模块路径
INTEGRATION_PATH = os.path.join(os.path.dirname(__file__), "integrations")
if INTEGRATION_PATH not in sys.path:
    sys.path.insert(0, INTEGRATION_PATH)

# 导入统一集成模块
try:
    from unified_quote_integration import CNCQuoteIntegrator, is_quote, quick_quote
    QUOTE_INTEGRATOR_AVAILABLE = True
except ImportError:
    QUOTE_INTEGRATOR_AVAILABLE = False
    logging.warning("报价集成模块不可用")

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("MainRouter")


# ==================== 正则规则 ====================

CNC_KEYWORDS = [
    # 价格相关
    r"报价",
    r"多少钱",
    r"询价",
    r"估价",
    r"算价",
    r"价格",
    r"费用",
    r"成本",
    
    # 交期相关
    r"交期",
    r"交货期",
    r"货期",
    r"工期",
    r"交付",
    
    # 加工相关
    r"加工费",
    r"制造.*报价",
    r"零件.*价格",
    r"CNC",
    r"数控",
    r"机加工",
    r"机加",
    r"车削",
    r"铣削",
    r"钻孔",
    
    # 材料相关
    r"铝合金",
    r"不锈钢",
    r"钛合金",
    r"铜.*件",
    r"钢.*件",
    r"铝.*件",
    
    # 工艺相关
    r"表面处理",
    r"阳极氧化",
    r"镀铬",
    r"镀镍",
    r"发黑",
    r"喷砂",
    r"抛光",
    
    # 图纸相关
    r"STEP",
    r"STL",
    r"图纸",
    r"三维",
    r"模型",
]

# 编译正则
CNC_PATTERN = re.compile("|".join(CNC_KEYWORDS), re.IGNORECASE)


# ==================== 主路由类 ====================

class MainRouter:
    """主路由器 - CNC报价优先"""
    
    def __init__(self):
        self.cnc_pattern = CNC_PATTERN
        if QUOTE_INTEGRATOR_AVAILABLE:
            self.quote_integrator = CNCQuoteIntegrator()
            logger.info("✅ 报价集成器已加载")
        else:
            self.quote_integrator = None
            logger.warning("⚠️ 报价集成器不可用")
    
    def is_cnc_request(self, text: str) -> bool:
        """判断是否为CNC报价请求"""
        if not text:
            return False
        return bool(self.cnc_pattern.search(text))
    
    def route(self, text: str, channel: str = "unknown", 
              fallback_handler: Optional[Callable] = None) -> Optional[Dict]:
        """
        主路由入口
        
        Args:
            text: 用户输入文本
            channel: 渠道名称 (qq/feishu/dingtalk/wecom/email/web)
            fallback_handler: 非CNC请求的备用处理器
        
        Returns:
            Dict: 处理结果，None表示交给其他处理器
        """
        # 1. 判断是否CNC请求
        if not self.is_cnc_request(text):
            logger.info(f"[{channel}] 非CNC请求，交给其他处理器")
            if fallback_handler:
                return fallback_handler(text, channel)
            return None
        
        # 2. CNC请求 → 调用报价系统
        logger.info(f"[{channel}] 🎯 CNC报价请求: {text[:50]}...")
        
        if self.quote_integrator:
            result = self.quote_integrator.process_quote_request(text, channel)
            if result and result.get("success"):
                logger.info(f"[{channel}] ✅ 报价成功")
                return result
            else:
                logger.warning(f"[{channel}] ⚠️ 报价失败: {result}")
                return result
        else:
            logger.error("报价集成器不可用")
            return {
                "success": False,
                "error": "报价系统暂不可用",
                "message": "抱歉，报价系统正在维护中，请稍后再试或联系客服。"
            }


# ==================== 快速接口 ====================

# 全局路由器实例
_router = None

def get_router() -> MainRouter:
    """获取全局路由器"""
    global _router
    if _router is None:
        _router = MainRouter()
    return _router


def route_message(text: str, channel: str = "unknown") -> Optional[Dict]:
    """快速路由接口"""
    return get_router().route(text, channel)


def check_cnc(text: str) -> bool:
    """快速检查是否CNC请求"""
    return get_router().is_cnc_request(text)


# ==================== 测试 ====================

if __name__ == "__main__":
    test_cases = [
        # CNC请求
        ("这个零件多少钱", "qq"),
        ("铝合金50件报价", "feishu"),
        ("不锈钢10个精密加工费用", "dingtalk"),
        ("交期能多快", "wecom"),
        ("帮我看看这个STEP图纸", "email"),
        
        # 非CNC请求
        ("今天天气怎么样", "qq"),
        ("帮我写个代码", "feishu"),
        ("翻译一下这段话", "dingtalk"),
    ]
    
    router = get_router()
    
    print("=" * 60)
    print("🧪 主路由测试")
    print("=" * 60)
    
    for text, channel in test_cases:
        print(f"\n[{channel}] 输入: {text}")
        
        if router.is_cnc_request(text):
            print(f"  🎯 CNC请求")
            result = router.route(text, channel)
            if result:
                print(f"  ✅ 处理结果: {result.get('success', False)}")
        else:
            print(f"  📝 非CNC请求，交给其他处理器")
    
    print("\n" + "=" * 60)