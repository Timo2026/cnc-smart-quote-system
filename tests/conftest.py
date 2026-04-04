#!/usr/bin/env python3
"""
CNC报价系统 - pytest配置

解决血泪教训中的"没有单元测试"问题
"""

import pytest
import sys
import os

# 添加模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def pytest_configure(config):
    """pytest配置"""
    print("=" * 60)
    print("pytest单元测试框架已加载")
    print("解决血泪教训: 没有单元测试")
    print("=" * 60)