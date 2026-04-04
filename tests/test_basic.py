#!/usr/bin/env python3
"""
CNC报价系统单元测试框架

P0优先任务 - 解决血泪教训中"没有单元测试"问题
"""

import pytest
import sys
import os

# 添加模块路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestModelAPIClient:
    """测试多模型API客户端"""
    
    def test_config_load(self):
        """测试配置加载"""
        from modules.model_api_client import ModelAPIClient
        
        client = ModelAPIClient()
        
        # 验证配置加载成功
        assert client.config is not None
        assert len(client.models) > 0
        
    def test_api_key_structure(self):
        """测试API Key结构（血泪教训核心）"""
        from modules.model_api_client import ModelAPIClient
        
        client = ModelAPIClient()
        
        # 验证API Key在正确位置
        assert "api_key" in client.config
        assert client.config["api_key"] != ""
        
        # 打印结构确认（避免嵌套错误）
        print(f"配置Keys: {list(client.config.keys())}")
        print(f"API Key长度: {len(client.config.get('api_key', ''))}")

class TestAdversarialEngine:
    """测试3模型对抗引擎"""
    
    def test_engine_init(self):
        """测试引擎初始化"""
        from modules.adversarial_3model import AdversarialEngine3Model
        
        engine = AdversarialEngine3Model()
        
        # 验证3模型配置
        assert len(engine.models) == 3
        assert "架构师" in engine.models
        assert "审核者" in engine.models
        assert "仲裁者" in engine.models
        
    def test_task_routing(self):
        """测试任务路由"""
        from modules.adversarial_3model import AdversarialEngine3Model
        
        engine = AdversarialEngine3Model()
        
        # 验证路由规则
        assert engine.route_task("设计") == "qwen3.5-plus"
        assert engine.route_task("编码") == "qwen3.5-plus"
        assert engine.route_task("审查") == "glm-4.7"

class TestFileSendValidator:
    """测试文件发送验证器"""
    
    def test_file_create_and_verify(self):
        """测试文件创建+验证流程"""
        import tempfile
        
        # 创建临时测试文件
        test_path = os.path.join(tempfile.gettempdir(), "test_file.txt")
        test_content = "这是测试内容"
        
        # Step 1: write
        with open(test_path, "w") as f:
            f.write(test_content)
        
        # Step 2: ls验证
        assert os.path.exists(test_path)
        
        # Step 3: 检查大小
        file_size = os.path.getsize(test_path)
        assert file_size > 0
        
        # 清理
        os.remove(test_path)

class TestSCPVWrapper:
    """测试SCPV协议包装器"""
    
    def test_hard_prompt_detection(self):
        """测试硬提示词检测"""
        from modules.scpv_wrapper import SCPVWrapper
        
        wrapper = SCPVWrapper()
        
        # 测试检测硬提示词
        hard_prompts = [
            "请提供材质",
            "请输入数量",
            "是什么材料",
            "需要什么参数"
        ]
        
        for prompt in hard_prompts:
            assert wrapper.detect_hard_prompt(prompt) == True

# ==================== 运行测试 ====================

if __name__ == "__main__":
    print("=" * 60)
    print("CNC报价系统单元测试")
    print("=" * 60)
    
    # 运行pytest
    pytest.main([__file__, "-v", "--tb=short"])