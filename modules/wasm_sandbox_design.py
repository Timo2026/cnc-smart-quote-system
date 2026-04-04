"""
WASM沙箱安全机制 - 设计方案（Python实现）
基于 UCToo/agentskills-runtime 的 wasm_sandbox.cj 学习

Author: 海狸 🦫
Date: 2026-04-03
"""

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from pathlib import Path
from enum import Enum


class CapabilityType(Enum):
    """能力类型枚举"""
    FILESYSTEM_READ = "filesystem_read"
    FILESYSTEM_WRITE = "filesystem_write"
    NETWORK_ACCESS = "network_access"
    EXECUTE_COMMAND = "execute_command"
    ENVIRONMENT_VARIABLES = "environment_variables"


@dataclass
class Capability:
    """能力定义"""
    type: CapabilityType
    resources: List[str]  # 允许的资源列表
    
    def to_dict(self) -> dict:
        return {
            "type": self.type.value,
            "resources": self.resources
        }


@dataclass
class SecurityPolicy:
    """安全策略"""
    allowed_origins: List[str] = field(default_factory=list)
    blocked_origins: List[str] = field(default_factory=list)
    max_execution_time_ms: int = 30000  # 30秒
    max_memory: int = 100 * 1024 * 1024  # 100MB
    allow_file_system: bool = True
    allow_network: bool = False
    allow_command_execution: bool = False
    
    def validate_skill(self, skill_path: str) -> bool:
        """验证技能来源"""
        # 检查是否来自允许的来源
        for origin in self.allowed_origins:
            if skill_path.startswith(origin):
                return True
        
        # 检查是否来自禁止的来源
        for blocked in self.blocked_origins:
            if skill_path.startswith(blocked):
                return False
        
        # 默认允许本地路径
        if os.path.exists(skill_path):
            return True
        
        return False


@dataclass
class ResourceLimits:
    """资源限制"""
    max_concurrent_executions: int = 5
    max_memory_per_execution: int = 50 * 1024 * 1024  # 50MB
    max_network_bytes: int = 10 * 1024 * 1024  # 10MB
    max_file_operations: int = 100
    max_cpu_time_ms: int = 10000  # 10秒


class ResourceQuotaManager:
    """资源配额管理器"""
    
    def __init__(self, limits: ResourceLimits):
        self.limits = limits
        self._current_executions = 0
        self._lock = threading.Lock()
    
    def can_execute(self) -> bool:
        """检查是否可以执行"""
        with self._lock:
            return self._current_executions < self.limits.max_concurrent_executions
    
    def start_execution(self) -> None:
        """开始执行"""
        with self._lock:
            if self._current_executions < self.limits.max_concurrent_executions:
                self._current_executions += 1
            else:
                raise ResourceQuotaException("Maximum concurrent executions reached")
    
    def end_execution(self) -> None:
        """结束执行"""
        with self._lock:
            if self._current_executions > 0:
                self._current_executions -= 1


class CapabilityManager:
    """能力管理器"""
    
    def __init__(self):
        self._allowed_capabilities: Set[CapabilityType] = {
            CapabilityType.FILESYSTEM_READ,
            CapabilityType.ENVIRONMENT_VARIABLES
        }
    
    def validate_capabilities(self, capabilities: List[Capability]) -> bool:
        """验证能力"""
        for cap in capabilities:
            if cap.type not in self._allowed_capabilities:
                print(f"[CapabilityManager] Capability not allowed: {cap.type}")
                return False
        return True
    
    def add_allowed_capability(self, cap_type: CapabilityType) -> None:
        """添加允许的能力"""
        self._allowed_capabilities.add(cap_type)
    
    def remove_allowed_capability(self, cap_type: CapabilityType) -> None:
        """移除允许的能力"""
        self._allowed_capabilities.discard(cap_type)


class WasmSandbox:
    """WASM沙箱（Python实现）"""
    
    def __init__(
        self,
        security_policy: SecurityPolicy,
        resource_quota_manager: ResourceQuotaManager,
        capability_manager: CapabilityManager
    ):
        self.security_policy = security_policy
        self.resource_quota_manager = resource_quota_manager
        self.capability_manager = capability_manager
        self._audit_log: List[str] = []
    
    def execute_skill(
        self,
        skill_path: str,
        args: Dict[str, str],
        capabilities: List[Capability]
    ) -> str:
        """在沙箱中执行技能"""
        
        # 1. 验证技能
        if not self.security_policy.validate_skill(skill_path):
            self._log_audit(f"DENY: Skill validation failed: {skill_path}")
            raise SecurityException("Skill failed security validation")
        
        # 2. 检查资源配额
        if not self.resource_quota_manager.can_execute():
            self._log_audit(f"DENY: Insufficient resources for: {skill_path}")
            raise ResourceQuotaException("Insufficient resources for skill execution")
        
        # 3. 验证能力
        if not self.capability_manager.validate_capabilities(capabilities):
            self._log_audit(f"DENY: Invalid capabilities for: {skill_path}")
            raise CapabilityException("Invalid capabilities for skill execution")
        
        # 4. 创建受限执行上下文
        context = self._create_execution_context(args, capabilities)
        
        # 5. 开始执行
        self.resource_quota_manager.start_execution()
        start_time = time.time()
        
        try:
            # 6. 在沙箱中执行
            result = self._execute_in_sandbox(skill_path, context)
            
            # 7. 检查执行时间
            elapsed_ms = int((time.time() - start_time) * 1000)
            if elapsed_ms > self.security_policy.max_execution_time_ms:
                self._log_audit(f"DENY: Execution timeout: {elapsed_ms}ms")
                raise SecurityException("Execution timeout")
            
            self._log_audit(f"ALLOW: Skill executed: {skill_path}")
            return result
            
        finally:
            self.resource_quota_manager.end_execution()
    
    def _create_execution_context(
        self,
        args: Dict[str, str],
        capabilities: List[Capability]
    ) -> Dict:
        """创建执行上下文"""
        context = {
            "args": args,
            "allowed_paths": [],
            "allowed_hosts": [],
            "allowed_commands": [],
            "allowed_env_vars": []
        }
        
        # 应用能力限制
        for cap in capabilities:
            if cap.type == CapabilityType.FILESYSTEM_READ:
                context["allowed_paths"].extend(cap.resources)
            elif cap.type == CapabilityType.NETWORK_ACCESS:
                context["allowed_hosts"].extend(cap.resources)
            elif cap.type == CapabilityType.EXECUTE_COMMAND:
                context["allowed_commands"].extend(cap.resources)
            elif cap.type == CapabilityType.ENVIRONMENT_VARIABLES:
                context["allowed_env_vars"].extend(cap.resources)
        
        return context
    
    def _execute_in_sandbox(self, skill_path: str, context: Dict) -> str:
        """在沙箱中执行（Python模拟实现）"""
        # ⚠️ 注意：这是Python模拟实现，真正的WASM执行需要：
        # 1. 使用 Python WASM runtime（如 wasmer-python, wasm3）
        # 2. 加载 .wasm 文件
        # 3. 在 WASM 虚拟机中执行
        
        # 当前实现：使用 subprocess + 临时目录隔离
        temp_dir = tempfile.mkdtemp(prefix="wasm_sandbox_")
        
        try:
            # 限制文件访问
            allowed_paths = context.get("allowed_paths", [])
            
            # 模拟执行
            if os.path.exists(skill_path):
                # 检查是否在允许路径内
                skill_dir = os.path.dirname(skill_path)
                if allowed_paths and skill_dir not in allowed_paths:
                    raise SecurityException(f"Path not allowed: {skill_dir}")
                
                # 执行脚本（受限环境）
                result = subprocess.run(
                    ["python3", skill_path],
                    capture_output=True,
                    text=True,
                    timeout=self.security_policy.max_execution_time_ms / 1000,
                    cwd=temp_dir,
                    env={k: os.environ.get(k, "") for k in context.get("allowed_env_vars", [])}
                )
                
                if result.returncode == 0:
                    return result.stdout
                else:
                    raise SecurityException(f"Execution failed: {result.stderr}")
            
            return "Skill executed successfully in sandbox"
            
        finally:
            # 清理临时目录
            os.system(f"rm -rf {temp_dir}")
    
    def _log_audit(self, message: str) -> None:
        """记录审计日志"""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self._audit_log.append(f"[{timestamp}] {message}")
    
    def get_audit_log(self) -> List[str]:
        """获取审计日志"""
        return self._audit_log.copy()


class SecurityException(Exception):
    """安全异常"""
    pass


class ResourceQuotaException(Exception):
    """资源配额异常"""
    pass


class CapabilityException(Exception):
    """能力异常"""
    pass


# ==================== 使用示例 ====================

def create_default_sandbox() -> WasmSandbox:
    """创建默认沙箱"""
    policy = SecurityPolicy(
        allowed_origins=["/home/admin/.openclaw/workspace/skills/"],
        max_execution_time_ms=30000,
        max_memory=100 * 1024 * 1024,
        allow_file_system=True,
        allow_network=False
    )
    
    limits = ResourceLimits(
        max_concurrent_executions=3,
        max_memory_per_execution=50 * 1024 * 1024
    )
    
    quota_manager = ResourceQuotaManager(limits)
    capability_manager = CapabilityManager()
    
    return WasmSandbox(policy, quota_manager, capability_manager)


def test_wasm_sandbox():
    """测试沙箱"""
    sandbox = create_default_sandbox()
    
    # 测试技能执行
    try:
        result = sandbox.execute_skill(
            skill_path="/home/admin/.openclaw/workspace/skills/weather/SKILL.md",
            args={"location": "Beijing"},
            capabilities=[
                Capability(CapabilityType.FILESYSTEM_READ, ["/tmp"])
            ]
        )
        print(f"✅ Execution result: {result}")
        
    except SecurityException as e:
        print(f"❌ Security error: {e}")
    except ResourceQuotaException as e:
        print(f"❌ Resource error: {e}")
    except CapabilityException as e:
        print(f"❌ Capability error: {e}")
    
    # 打印审计日志
    print("\n=== Audit Log ===")
    for log in sandbox.get_audit_log():
        print(log)


if __name__ == "__main__":
    test_wasm_sandbox()