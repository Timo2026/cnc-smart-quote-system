#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
阅后即焚统一处理模块
全渠道（QQ/邮件/5000端口）报价后自动删除原文件

作者: 海狸 🦫
版本: v1.0
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def burn_file(file_path: str, source: str = "unknown") -> bool:
    """
    阅后即焚：删除文件
    
    Args:
        file_path: 文件路径
        source: 来源标识（qq/email/api5000）
    
    Returns:
        是否删除成功
    """
    if not file_path:
        return False
    
    if not os.path.exists(file_path):
        logger.warning(f"[{source}] 文件不存在，无法删除: {file_path}")
        return False
    
    try:
        os.remove(file_path)
        logger.info(f"🔥 [{source}] 阅后即焚成功: {os.path.basename(file_path)}")
        return True
    except Exception as e:
        logger.error(f"❌ [{source}] 删除失败: {e}")
        return False


def burn_after_quote(file_path: str, order_data: dict) -> dict:
    """
    报价后执行阅后即焚
    
    Args:
        file_path: 文件路径
        order_data: 订单数据
    
    Returns:
        更新后的订单数据（包含删除状态）
    """
    source = order_data.get('source', 'unknown')
    
    # 检查是否需要阅后即焚
    if not order_data.get('_burn_after_quote', True):
        return order_data
    
    # 执行删除
    success = burn_file(file_path, source)
    
    # 更新订单数据
    order_data['_file_burned'] = success
    order_data['_original_filename'] = os.path.basename(file_path) if file_path else None
    
    return order_data


# 便捷函数
def is_burn_enabled() -> bool:
    """检查阅后即焚是否启用"""
    # 可以从配置文件读取
    return True


if __name__ == "__main__":
    print("阅后即焚统一处理模块 v1.0")
    print("支持渠道: QQ / 邮件 / 5000端口")
