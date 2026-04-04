#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QQ报价完整流程处理器
集成报价生成 + 阅后即焚 + 结果展示

作者: 海狸 🦫
版本: v1.0
"""

import logging
from typing import Dict, Optional, Tuple

# 导入QQ报价处理器
from qq_quote_handler import (
    handle_quote_message,
    SocraticResponder,
    BURN_INTEGRATION_AVAILABLE
)

# 导入报价引擎（假设存在）
try:
    from modules.quote_engine import calculate_quote
    QUOTE_ENGINE_AVAILABLE = True
except ImportError:
    QUOTE_ENGINE_AVAILABLE = False
    logging.warning("报价引擎未找到，使用模拟报价")

logger = logging.getLogger(__name__)


def process_complete_quote(
    user_id: str,
    message: str,
    file_path: str = None,
    file_name: str = None
) -> Tuple[bool, str, Optional[Dict]]:
    """
    完整报价流程（含阅后即焚）
    
    Args:
        user_id: 用户ID
        message: 消息文本
        file_path: 文件路径
        file_name: 文件名
    
    Returns:
        (success, reply_text, quote_result)
    """
    # 1. 处理报价消息
    should_quote, reply_text, order_data = handle_quote_message(
        user_id, message, file_path, file_name
    )
    
    # 如果不需要报价，直接返回
    if not should_quote:
        return False, reply_text, None
    
    # 如果没有订单数据，返回错误
    if not order_data:
        return False, "❌ 报价数据获取失败", None
    
    # 2. 计算报价
    if QUOTE_ENGINE_AVAILABLE:
        try:
            quote_result = calculate_quote(order_data)
        except Exception as e:
            logger.error(f"报价计算失败: {e}")
            return False, f"❌ 报价计算失败: {e}", None
    else:
        # 模拟报价
        quote_result = {
            'part_name': order_data.get('file_name', '零件'),
            'material': order_data.get('material', '-'),
            'quantity': order_data.get('quantity', 1),
            'tolerance': order_data.get('tolerance', '-'),
            'surface_finish': order_data.get('surface_finish', '-'),
            'material_cost': 100.0,
            'machining_cost': 200.0,
            'surface_cost': 50.0,
            'unit_price': 350.0,
            'total_price': 350.0 * order_data.get('quantity', 1),
            'lead_time_days': 5
        }
    
    # 3. 🔥 执行阅后即焚
    if BURN_INTEGRATION_AVAILABLE:
        try:
            from ephemeral_integration import integrate_with_quote_handler
            quote_result = integrate_with_quote_handler(
                file_path=order_data.get('file_path'),
                order_data=order_data,
                quote_result=quote_result
            )
            logger.info(f"✅ 阅后即焚执行完成: {quote_result.get('_burn_after_quote')}")
        except Exception as e:
            logger.error(f"阅后即焚执行失败: {e}")
            quote_result['_burn_after_quote'] = {
                'enabled': True,
                'success': False,
                'message': f'执行失败: {e}'
            }
    
    # 4. 生成回复文本
    reply_text = SocraticResponder.generate_quote_result(quote_result)
    
    return True, reply_text, quote_result


# 便捷函数
def quick_quote(user_id: str, message: str = "报价", file_path: str = None, file_name: str = None) -> str:
    """
    快速报价（返回回复文本）
    
    Args:
        user_id: 用户ID
        message: 消息文本
        file_path: 文件路径
        file_name: 文件名
    
    Returns:
        回复文本
    """
    success, reply, result = process_complete_quote(user_id, message, file_path, file_name)
    return reply or "请提供更多信息"


if __name__ == "__main__":
    # 测试
    print("=== QQ报价完整流程测试 ===")
    
    # 模拟用户上传文件
    test_file = "/tmp/test_part.step"
    with open(test_file, 'w') as f:
        f.write("TEST STEP FILE")
    
    # 测试报价
    success, reply, result = process_complete_quote(
        user_id="TEST_USER",
        message="材料AL6061，5件，精密，阳极氧化",
        file_path=test_file,
        file_name="test_part.step"
    )
    
    print(f"成功: {success}")
    print(f"回复: {reply}")
    print(f"结果: {result}")