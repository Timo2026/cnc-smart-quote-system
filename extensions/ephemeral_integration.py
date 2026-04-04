#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
阅后即焚集成模块 - QQ报价专用
在报价完成后自动删除原文件

作者: 海狸 🦫
版本: v1.1 - 修复实际调用问题
"""

import os
import sys
import logging
from typing import Optional, Dict, Tuple

# 添加模块路径
MODULE_PATH = os.path.expanduser("~/.openclaw/workspace/cnc_quote_system/modules")
if MODULE_PATH not in sys.path:
    sys.path.insert(0, MODULE_PATH)

# 导入阅后即焚处理器
try:
    from ephemeral_handler import burn_file, burn_after_quote
    BURN_AVAILABLE = True
    logging.info("✅ 阅后即焚模块加载成功")
except ImportError as e:
    BURN_AVAILABLE = False
    logging.warning(f"⚠️ 阅后即焚模块加载失败: {e}")

logger = logging.getLogger(__name__)


def process_burn_after_quote(
    file_path: Optional[str],
    order_data: Dict,
    source: str = "qq"
) -> Tuple[Dict, bool, str]:
    """
    报价后处理阅后即焚
    
    Args:
        file_path: 原始文件路径
        order_data: 订单数据
        source: 来源渠道
    
    Returns:
        (updated_order_data, burn_success, message)
    """
    if not BURN_AVAILABLE:
        logger.warning("阅后即焚功能不可用")
        return order_data, False, "阅后即焚功能未启用"
    
    if not file_path:
        logger.warning("无文件路径，跳过阅后即焚")
        return order_data, False, "无文件"
    
    # 检查是否启用阅后即焚
    if not order_data.get('_burn_after_quote', True):
        logger.info("用户禁用阅后即焚")
        return order_data, False, "用户禁用"
    
    # 执行删除
    try:
        success = burn_file(file_path, source)
        
        if success:
            # 更新订单数据
            order_data['_file_burned'] = True
            order_data['_burn_time'] = __import__('time').time()
            order_data['_original_filename'] = os.path.basename(file_path)
            
            message = f"🔥 原文件已自动销毁: {os.path.basename(file_path)}"
            logger.info(message)
            
            return order_data, True, message
        else:
            return order_data, False, "删除失败"
            
    except Exception as e:
        logger.error(f"阅后即焚执行失败: {e}")
        return order_data, False, f"执行失败: {e}"


def enhance_quote_result(result: Dict, burn_info: Tuple[Dict, bool, str]) -> Dict:
    """
    增强报价结果，添加阅后即焚信息
    
    Args:
        result: 原始报价结果
        burn_info: 阅后即焚处理结果
    
    Returns:
        增强后的报价结果
    """
    updated_order, burn_success, burn_message = burn_info
    
    # 添加阅后即焚信息
    result['_burn_after_quote'] = {
        'enabled': True,
        'success': burn_success,
        'message': burn_message,
        'original_file': updated_order.get('_original_filename'),
        'burn_time': updated_order.get('_burn_time')
    }
    
    return result


def get_burn_display_message(result: Dict) -> str:
    """
    获取阅后即焚显示消息（用于前端）
    
    Args:
        result: 报价结果
    
    Returns:
        显示给用户的消息
    """
    burn_info = result.get('_burn_after_quote', {})
    
    if not burn_info.get('enabled'):
        return ""
    
    if burn_info.get('success'):
        return f"\n\n🔥 **安全提示**: 您的图纸文件已自动销毁，保护您的知识产权。"
    else:
        return f"\n\n⚠️ **安全提示**: 文件自动销毁失败，请手动删除。"


# ==================== 便捷集成函数 ====================

def integrate_with_quote_handler(file_path: str, order_data: dict, quote_result: dict) -> dict:
    """
    与QQ报价处理器集成的便捷函数
    
    用法:
        # 在报价完成后调用
        quote_result = integrate_with_quote_handler(
            session.file_path,
            order_data,
            quote_result
        )
    
    Args:
        file_path: 原始文件路径
        order_data: 订单数据
        quote_result: 报价结果
    
    Returns:
        更新后的报价结果
    """
    # 执行阅后即焚
    updated_order, burn_success, burn_message = process_burn_after_quote(
        file_path,
        order_data,
        source="qq"
    )
    
    # 增强报价结果
    enhanced_result = enhance_quote_result(quote_result, (updated_order, burn_success, burn_message))
    
    return enhanced_result


if __name__ == "__main__":
    # 测试
    print("=== 阅后即焚集成测试 ===")
    
    test_file = "/tmp/test_quote.step"
    with open(test_file, 'w') as f:
        f.write("test")
    
    test_order = {
        'order_id': 'TEST-001',
        '_burn_after_quote': True
    }
    
    test_result = {
        'total_price': 1000.0,
        'part_name': '测试零件'
    }
    
    # 测试集成
    result = integrate_with_quote_handler(test_file, test_order, test_result)
    
    print(f"报价结果: {result}")
    print(f"显示消息: {get_burn_display_message(result)}")
    
    # 验证文件已删除
    print(f"文件存在: {os.path.exists(test_file)}")