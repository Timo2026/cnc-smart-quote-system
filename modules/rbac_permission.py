"""
RBAC权限体系 - 设计方案（Python实现）
基于 UCToo/agentskills-runtime 的 RequirePermissionMiddleware.cj 学习

标准RBAC模型: 用户 → 角色 → 权限

Author: 海狸 🦫
Date: 2026-04-03
"""

import json
import os
import sqlite3
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from pathlib import Path
from enum import Enum
import hashlib


class PermissionLevel(Enum):
    """权限级别"""
    ADMIN = "admin"        # 管理员（全部权限）
    USER = "user"          # 普通用户
    GUEST = "guest"        # 游客（仅读权限）
    SKILL_EXECUTOR = "skill_executor"  # 技能执行者


@dataclass
class User:
    """用户"""
    id: str
    name: str
    email: Optional[str] = None
    roles: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "roles": self.roles
        }


@dataclass
class Role:
    """角色"""
    id: str
    name: str
    description: str
    permissions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "permissions": self.permissions
        }


@dataclass
class Permission:
    """权限"""
    id: str
    name: str
    route: str
    method: str  # GET, POST, PUT, DELETE
    description: str
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "route": self.route,
            "method": self.method,
            "description": self.description
        }


class RBACManager:
    """RBAC权限管理器"""
    
    def __init__(self, db_path: str = "/home/admin/.openclaw/workspace/data/rbac.db"):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self) -> None:
        """初始化数据库"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建用户表
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # 创建角色表
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # 创建权限表
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS permissions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            route TEXT NOT NULL,
            method TEXT NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # 创建用户-角色关联表 (user_has_roles)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_has_roles (
            user_id TEXT NOT NULL,
            role_id TEXT NOT NULL,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, role_id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (role_id) REFERENCES roles(id)
        )
        """)
        
        # 创建角色-权限关联表 (role_has_permission)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS role_has_permission (
            role_id TEXT NOT NULL,
            permission_id TEXT NOT NULL,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (role_id, permission_id),
            FOREIGN KEY (role_id) REFERENCES roles(id),
            FOREIGN KEY (permission_id) REFERENCES permissions(id)
        )
        """)
        
        conn.commit()
        conn.close()
        
        # 初始化默认数据
        self._init_default_data()
    
    def _init_default_data(self) -> None:
        """初始化默认角色和权限"""
        # 默认角色
        roles = [
            Role("admin", "管理员", "系统管理员，拥有全部权限", ["/*"]),
            Role("user", "普通用户", "普通用户，拥有基础权限", ["/api/v1/*"]),
            Role("guest", "游客", "游客，仅读权限", ["/api/v1/public/*"]),
            Role("skill_executor", "技能执行者", "可以执行技能", ["/skills/*", "/api/v1/skills/*"])
        ]
        
        # 默认权限
        permissions = [
            Permission("perm_all", "/*", "/*", "ANY", "全部权限"),
            Permission("perm_api", "/api/v1/*", "/api/v1/*", "ANY", "API全部权限"),
            Permission("perm_public", "/api/v1/public/*", "/api/v1/public/*", "GET", "公开API读权限"),
            Permission("perm_skills", "/skills/*", "/skills/*", "ANY", "技能执行权限")
        ]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 插入角色
        for role in roles:
            cursor.execute(
                "INSERT OR IGNORE INTO roles (id, name, description) VALUES (?, ?, ?)",
                (role.id, role.name, role.description)
            )
        
        # 插入权限
        for perm in permissions:
            cursor.execute(
                "INSERT OR IGNORE INTO permissions (id, name, route, method, description) VALUES (?, ?, ?, ?, ?)",
                (perm.id, perm.name, perm.route, perm.method, perm.description)
            )
        
        # 分配角色权限
        role_perm_map = {
            "admin": ["perm_all"],
            "user": ["perm_api"],
            "guest": ["perm_public"],
            "skill_executor": ["perm_skills", "perm_api"]
        }
        
        for role_id, perm_ids in role_perm_map.items():
            for perm_id in perm_ids:
                cursor.execute(
                    "INSERT OR IGNORE INTO role_has_permission (role_id, permission_id) VALUES (?, ?)",
                    (role_id, perm_id)
                )
        
        conn.commit()
        conn.close()
    
    def create_user(self, user: User) -> None:
        """创建用户"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "INSERT INTO users (id, name, email) VALUES (?, ?, ?)",
            (user.id, user.name, user.email)
        )
        
        # 分配角色
        for role_id in user.roles:
            cursor.execute(
                "INSERT INTO user_has_roles (user_id, role_id) VALUES (?, ?)",
                (user.id, role_id)
            )
        
        conn.commit()
        conn.close()
    
    def get_user_roles(self, user_id: str) -> List[Role]:
        """获取用户角色"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT r.id, r.name, r.description
        FROM roles r
        JOIN user_has_roles uhr ON r.id = uhr.role_id
        WHERE uhr.user_id = ?
        """, (user_id,))
        
        roles = []
        for row in cursor.fetchall():
            role = Role(row[0], row[1], row[2])
            role.permissions = self.get_role_permissions(role.id)
            roles.append(role)
        
        conn.close()
        return roles
    
    def get_role_permissions(self, role_id: str) -> List[str]:
        """获取角色权限"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT p.name
        FROM permissions p
        JOIN role_has_permission rhp ON p.id = rhp.permission_id
        WHERE rhp.role_id = ?
        """, (role_id,))
        
        permissions = [row[0] for row in cursor.fetchall()]
        conn.close()
        return permissions
    
    def check_permission(
        self,
        user_id: str,
        route: str,
        method: str = "GET"
    ) -> bool:
        """检查用户权限"""
        
        # 1. 获取用户角色
        roles = self.get_user_roles(user_id)
        if not roles:
            return False
        
        # 2. 收集所有权限
        all_permissions: Set[str] = set()
        for role in roles:
            all_permissions.update(role.permissions)
        
        # 3. 检查通配符权限
        if "/*" in all_permissions:
            return True
        
        # 4. 检查路由匹配
        for perm in all_permissions:
            # 精确匹配
            if perm == route:
                return True
            
            # 通配符匹配
            if perm.endswith("/*"):
                prefix = perm[:-2]
                if route.startswith(prefix):
                    return True
            
            # 路由参数匹配
            if self._match_route_pattern(perm, route):
                return True
        
        return False
    
    def _match_route_pattern(self, pattern: str, route: str) -> bool:
        """路由模式匹配（支持 :id 等参数）"""
        pattern_parts = pattern.split("/")
        route_parts = route.split("/")
        
        if len(pattern_parts) != len(route_parts):
            return False
        
        for i in range(len(pattern_parts)):
            p_part = pattern_parts[i]
            r_part = route_parts[i]
            
            # 路由参数匹配
            if p_part.startswith(":"):
                continue
            
            # 精确匹配
            if p_part != r_part:
                return False
        
        return True
    
    def assign_role(self, user_id: str, role_id: str) -> None:
        """给用户分配角色"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "INSERT OR IGNORE INTO user_has_roles (user_id, role_id) VALUES (?, ?)",
            (user_id, role_id)
        )
        
        conn.commit()
        conn.close()
    
    def remove_role(self, user_id: str, role_id: str) -> None:
        """移除用户角色"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "DELETE FROM user_has_roles WHERE user_id = ? AND role_id = ?",
            (user_id, role_id)
        )
        
        conn.commit()
        conn.close()


class RequirePermissionMiddleware:
    """权限检查中间件"""
    
    def __init__(self, rbac_manager: RBACManager):
        self.rbac_manager = rbac_manager
    
    def check(self, user_id: str, route: str, method: str = "GET") -> dict:
        """检查权限"""
        
        # 检查是否是公开路由
        if self._is_public_route(route):
            return {"allowed": True, "reason": "Public route"}
        
        # 检查权限
        if self.rbac_manager.check_permission(user_id, route, method):
            return {"allowed": True, "reason": "Permission granted"}
        
        return {"allowed": False, "reason": "No permission"}
    
    def _is_public_route(self, route: str) -> bool:
        """检查是否是公开路由"""
        public_routes = [
            "/login",
            "/logout",
            "/signin",
            "/signup",
            "/health",
            "/",
            "/api/v1/public/"
        ]
        
        for pub in public_routes:
            if route.startswith(pub) or route == pub:
                return True
        
        return False


# ==================== 使用示例 ====================

def test_rbac():
    """测试RBAC权限体系"""
    manager = RBACManager()
    
    # 创建测试用户
    admin = User("admin001", "海狸管理员", email="admin@example.com", roles=["admin"])
    user = User("user001", "普通用户", email="user@example.com", roles=["user"])
    guest = User("guest001", "游客", roles=["guest"])
    
    manager.create_user(admin)
    manager.create_user(user)
    manager.create_user(guest)
    
    # 测试权限检查
    middleware = RequirePermissionMiddleware(manager)
    
    print("=== 权限检查测试 ===")
    
    # 管理员测试
    result = middleware.check("admin001", "/api/v1/skills/execute", "POST")
    print(f"管理员访问 /api/v1/skills/execute: {result}")
    
    # 普通用户测试
    result = middleware.check("user001", "/api/v1/skills/execute", "POST")
    print(f"普通用户访问 /api/v1/skills/execute: {result}")
    
    # 游客测试
    result = middleware.check("guest001", "/api/v1/public/weather", "GET")
    print(f"游客访问 /api/v1/public/weather: {result}")
    
    result = middleware.check("guest001", "/api/v1/admin/settings", "GET")
    print(f"游客访问 /api/v1/admin/settings: {result}")


if __name__ == "__main__":
    test_rbac()