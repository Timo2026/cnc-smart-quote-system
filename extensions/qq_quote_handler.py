#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC Quote Session Manager for QQ Bot
管理用户的报价会话，支持Socratic反问式交互
v1.3: 集成阅后即焚功能
"""

import os
import json
import time
import re
import logging
from typing import Dict, Optional, List, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime

# 导入统一数据层
sys_path = os.path.expanduser("~/.openclaw/workspace/data")
if sys_path not in os.sys.path:
    os.sys.path.insert(0, sys_path)

# 🔥 导入阅后即焚集成模块
try:
    from ephemeral_integration import integrate_with_quote_handler, get_burn_display_message
    BURN_INTEGRATION_AVAILABLE = True
    logging.info("✅ 阅后即焚集成模块加载成功")
except ImportError as e:
    BURN_INTEGRATION_AVAILABLE = False
    logging.warning(f"⚠️ 阅后即焚集成模块加载失败: {e}")

try:
    from data_layer import get_data_layer, QuoteRecord
    UNIFIED_DATA_AVAILABLE = True
except ImportError:
    UNIFIED_DATA_AVAILABLE = False

logger = logging.getLogger(__name__)

# 会话存储目录
SESSION_DIR = os.path.expanduser("~/.openclaw/qqbot/quote_sessions")
DOWNLOAD_DIR = os.path.expanduser("~/.openclaw/qqbot/downloads")
SESSION_TIMEOUT_MINUTES = 30


@dataclass
class QuoteSession:
    """报价会话数据"""
    user_id: str
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    material: Optional[str] = None
    quantity: Optional[int] = None
    tolerance: Optional[str] = None
    surface_finish: Optional[str] = None
    created_at: str = None
    updated_at: str = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
        if self.updated_at is None:
            self.updated_at = datetime.now().isoformat()
    
    def is_complete(self) -> bool:
        """检查必填参数是否完整"""
        return all([
            self.file_path is not None,
            self.material is not None,
            self.quantity is not None,
            self.tolerance is not None,
            self.surface_finish is not None
        ])
    
    def missing_fields(self) -> List[str]:
        """返回缺失的必填项"""
        missing = []
        if self.file_path is None:
            missing.append("图纸文件")
        if self.material is None:
            missing.append("材料")
        if self.quantity is None:
            missing.append("数量")
        if self.tolerance is None:
            missing.append("精度")
        if self.surface_finish is None:
            missing.append("表面处理")
        return missing
    
    def to_dict(self) -> dict:
        return asdict(self)


class QuoteSessionManager:
    """报价会话管理器 - v1.2 统一数据层版"""
    
    def __init__(self):
        os.makedirs(SESSION_DIR, exist_ok=True)
        self.sessions: Dict[str, QuoteSession] = {}
        self._load_sessions()
    
    def _session_file(self, user_id: str) -> str:
        return os.path.join(SESSION_DIR, f"{user_id}_quote.json")
    
    def _load_sessions(self):
        """加载所有会话"""
        # 优先从统一数据库加载
        if UNIFIED_DATA_AVAILABLE:
            try:
                dl = get_data_layer()
                # TODO: 从数据库加载活跃会话
                logger.info("使用统一数据库管理会话")
            except Exception as e:
                logger.warning(f"统一数据库会话加载失败: {e}")
        
        # 兼容：从文件加载
        for filename in os.listdir(SESSION_DIR):
            if filename.endswith("_quote.json"):
                user_id = filename.replace("_quote.json", "")
                filepath = os.path.join(SESSION_DIR, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        self.sessions[user_id] = QuoteSession(**data)
                except Exception as e:
                    logger.error(f"Failed to load session {user_id}: {e}")
    
    def save_session(self, session: QuoteSession):
        """保存会话 - 同时保存到统一数据库和本地文件"""
        session.updated_at = datetime.now().isoformat()
        
        # 保存到统一数据库
        if UNIFIED_DATA_AVAILABLE:
            try:
                dl = get_data_layer()
                dl.update_session(
                    f"qq_{session.user_id}",
                    material=session.material,
                    quantity=session.quantity,
                    tolerance=session.tolerance,
                    surface_finish=session.surface_finish,
                    file_path=session.file_path,
                    file_name=session.file_name
                )
            except Exception as e:
                logger.warning(f"统一数据库保存失败: {e}")
        
        # 保存到本地文件 (兼容)
        filepath = self._session_file(session.user_id)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(session.to_dict(), f, ensure_ascii=False, indent=2)
            self.sessions[session.user_id] = session
        except Exception as e:
            logger.error(f"Failed to save session {session.user_id}: {e}")
    
    def get_session(self, user_id: str) -> Optional[QuoteSession]:
        """获取用户会话"""
        session = self.sessions.get(user_id)
        if session:
            # 检查是否过期
            updated = datetime.fromisoformat(session.updated_at)
            if (datetime.now() - updated).total_seconds() > SESSION_TIMEOUT_MINUTES * 60:
                self.clear_session(user_id)
                return None
        return session
    
    def create_session(self, user_id: str, file_path: str = None, file_name: str = None) -> QuoteSession:
        """创建新会话"""
        session = QuoteSession(
            user_id=user_id,
            file_path=file_path,
            file_name=file_name
        )
        self.save_session(session)
        return session
    
    def update_session(self, user_id: str, **kwargs) -> QuoteSession:
        """更新会话"""
        session = self.get_session(user_id)
        if session is None:
            session = QuoteSession(user_id=user_id)
        
        for key, value in kwargs.items():
            if hasattr(session, key):
                setattr(session, key, value)
        
        self.save_session(session)
        return session
    
    def clear_session(self, user_id: str):
        """清除会话"""
        if user_id in self.sessions:
            del self.sessions[user_id]
        filepath = self._session_file(user_id)
        if os.path.exists(filepath):
            os.remove(filepath)


class ParameterExtractor:
    """参数提取器"""
    
    # 材料关键词映射
    MATERIAL_PATTERNS = {
        r'6061|铝6061|al6061|铝合金6061': 'AL6061',
        r'5052|铝5052|al5052': 'AL5052',
        r'7075|铝7075|al7075': 'AL7075',
        r'304|304不锈钢|sus304': 'SUS304',
        r'316|316不锈钢|sus316': 'SUS316',
        r'45#|45号钢|45钢': '45#',
        r'tc4|钛合金|ti6al4v': 'TC4',
        r'h59|黄铜': 'H59',
        r't2|紫铜': 'T2',
        r'abs': 'ABS',
        r'pom|赛钢': 'POM',
        r'尼龙|pa66': 'PA66',
    }
    
    @classmethod
    def extract_material(cls, text: str) -> Optional[str]:
        """提取材料"""
        text_lower = text.lower()
        for pattern, material in cls.MATERIAL_PATTERNS.items():
            if re.search(pattern, text_lower, re.IGNORECASE):
                return material
        return None
    
    @classmethod
    def extract_quantity(cls, text: str) -> Optional[int]:
        """提取数量"""
        patterns = [
            r'(\d+)\s*件',
            r'(\d+)\s*个',
            r'数量\s*(\d+)',
            r'做\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return int(match.group(1))
        return None
    
    @classmethod
    def extract_tolerance(cls, text: str) -> Optional[str]:
        """提取精度"""
        if '超精密' in text or 'it6' in text.lower():
            return '超精密'
        if '精密' in text or 'it7' in text.lower():
            return '精密'
        if '普通' in text:
            return '普通'
        return None
    
    @classmethod
    def extract_surface(cls, text: str) -> Optional[str]:
        """提取表面处理"""
        surface_patterns = [
            (r'阳极氧化.*黑色|黑色.*阳极', '阳极氧化黑色'),
            (r'阳极氧化.*本色|本色.*阳极', '阳极氧化本色'),
            (r'阳极氧化|氧化', '阳极氧化本色'),
            (r'镀铬', '镀铬'),
            (r'镀镍', '镀镍'),
            (r'镀锌', '镀锌'),
            (r'发黑', '发黑'),
            (r'喷砂', '喷砂'),
            (r'抛光|镜面', '抛光'),
            (r'粉末喷涂|喷涂', '粉末喷涂'),
            (r'本色|不处理', '本色'),
        ]
        for pattern, surface in surface_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return surface
        return None
    
    @classmethod
    def extract_all(cls, text: str) -> Dict:
        """提取所有参数"""
        return {
            'material': cls.extract_material(text),
            'quantity': cls.extract_quantity(text),
            'tolerance': cls.extract_tolerance(text),
            'surface_finish': cls.extract_surface(text),
        }


class SocraticResponder:
    """Socratic反问生成器"""
    
    @staticmethod
    def generate_missing_prompt(missing: List[str], file_name: str = None) -> str:
        """生成缺失参数的反问提示"""
        if not missing:
            return None
        
        # 确定主提示
        if "图纸文件" in missing:
            return """📤 请发送您的图纸文件（.step/.stp/.stl格式）
支持最大50MB的3D模型文件。"""
        
        # 构建追问列表
        prompts = []
        
        if "材料" in missing:
            prompts.append("""🔩 **材料**：请告诉我材料是什么？
   常用材料：铝6061、304不锈钢、45#钢、钛合金TC4、黄铜、ABS""")
        
        if "数量" in missing:
            prompts.append("""🔢 **数量**：需要加工多少件？""")
        
        if "精度" in missing:
            prompts.append("""📏 **精度**：精度要求是什么？
   • 普通 (±0.1mm)
   • 精密 (±0.02mm)
   • 超精密 (±0.005mm)""")
        
        if "表面处理" in missing:
            prompts.append("""🎨 **表面处理**：
   • 阳极氧化（本色/黑色）
   • 镀铬/镀镍/镀锌
   • 喷砂/抛光
   • 本色（不处理）""")
        
        header = f"📋 **报价核对** - {file_name or '图纸'}\n"
        header += "为了确保精准报价，请补充以下信息：\n"
        
        return header + "\n".join(prompts) + "\n\n💡 提示：可以一次回复多个参数，如「材料304，5件，精密，阳极氧化」"
    
    @staticmethod
    def generate_quote_result(result: dict) -> str:
        """生成报价结果（含阅后即焚提示）"""
        lines = [
            f"✅ **报价完成** - {result.get('part_name', '图纸')}",
            "",
            "📊 **基本信息**：",
            f"   材料：{result.get('material', '-')}",
            f"   数量：{result.get('quantity', '-')}件",
            f"   精度：{result.get('tolerance', '-')}",
            f"   表面：{result.get('surface_finish', '-')}",
            "",
            "💰 **价格明细**：",
            f"   材料费：¥{result.get('material_cost', 0):.2f}",
            f"   加工费：¥{result.get('machining_cost', 0):.2f}",
            f"   表面费：¥{result.get('surface_cost', 0):.2f}",
            "   ────────────",
        ]
        
        # 补偿因子显示
        k_time = result.get('k_time', 1.0)
        k_risk = result.get('k_risk', 1.0)
        if k_time > 1.0 or k_risk > 1.0:
            lines.append(f"   ⚙️ 材料补偿：K_Time={k_time}, K_Risk={k_risk}")
        
        lines.extend([
            f"   💵 单价：¥{result.get('unit_price', 0):.2f}/件",
            f"   💰 总价：¥{result.get('total_price', 0):.2f}",
            "",
        ])
        
        # 毛坯信息
        stock_info = result.get('stock_info')
        if stock_info:
            lines.extend([
                "📦 **毛坯建议**：",
                f"   尺寸：{stock_info.get('dims', '-')}mm",
                f"   重量：{stock_info.get('weight', 0)}kg",
                "",
            ])
        
        lines.append(f"⏱️ 预估交期：{result.get('lead_time_days', '-')}个工作日")
        
        # 工艺建议
        recommendations = result.get('recommendations', [])
        if recommendations:
            lines.append("")
            lines.append("💡 **工艺建议**：")
            for rec in recommendations[:3]:
                lines.append(f"   • {rec}")
        
        # 🔥 阅后即焚提示
        burn_message = get_burn_display_message(result) if BURN_INTEGRATION_AVAILABLE else ""
        if burn_message:
            lines.append(burn_message)
        
        return "\n".join(lines)


# 全局实例
_session_manager = None

def get_session_manager() -> QuoteSessionManager:
    global _session_manager
    if _session_manager is None:
        _session_manager = QuoteSessionManager()
    return _session_manager


def handle_quote_message(user_id: str, message: str, file_path: str = None, file_name: str = None) -> Tuple[bool, str, Optional[dict]]:
    """
    处理报价消息的主入口
    
    Args:
        user_id: 用户ID
        message: 消息文本
        file_path: 文件路径（如果有附件）
        file_name: 文件名
    
    Returns:
        (should_quote, reply_text, quote_result)
        - should_quote: 是否应该调用报价引擎
        - reply_text: 回复文本（Socratic反问或结果）
        - quote_result: 报价结果（如果计算完成）
    """
    manager = get_session_manager()
    
    # 检查是否是重置命令
    if '重置' in message or '清除' in message:
        manager.clear_session(user_id)
        return False, "✅ 报价会话已清除，请重新发送图纸。", None
    
    # 获取或创建会话
    session = manager.get_session(user_id)
    
    # 如果有新文件，更新会话
    if file_path and _is_step_file(file_path):
        if session is None:
            session = manager.create_session(user_id, file_path, file_name)
        else:
            session = manager.update_session(user_id, file_path=file_path, file_name=file_name)
        
        # 提取消息中的参数
        params = ParameterExtractor.extract_all(message)
        for key, value in params.items():
            if value is not None:
                setattr(session, key, value)
                manager.save_session(session)
    
    # 如果没有会话，提示发送图纸
    if session is None:
        # 尝试从消息提取参数，可能是参数补全
        if '报价' in message:
            return False, "📤 请先发送您的图纸文件（.step/.stp/.stl格式）", None
        
        # 检查是否有参数，可能是用户在补充参数但没有会话
        params = ParameterExtractor.extract_all(message)
        if any(params.values()):
            return False, "📤 未找到关联的图纸，请先发送图纸文件。", None
        
        return False, None, None  # 不是报价相关消息
    
    # 提取参数并更新会话
    params = ParameterExtractor.extract_all(message)
    for key, value in params.items():
        if value is not None:
            setattr(session, key, value)
    
    manager.save_session(session)
    
    # 检查参数是否完整
    if session.is_complete():
        # 准备报价数据
        order_data = {
            'order_id': f"QQ-{user_id}-{int(time.time())}",
            'customer': f'QQ:{user_id}',
            'material': session.material,
            'volume_cm3': 100,  # 需要从几何分析获取
            'area_dm2': 20,
            'quantity': session.quantity,
            'machine_type': '3轴加工中心',
            'complexity': '中等',
            'urgency': '标准交期',
            'raw_text': f'{session.material}, {session.surface_finish}',
            'tolerance': session.tolerance,
            'surface_finish': session.surface_finish,
            'file_path': session.file_path,
            'source': 'qq',
            '_burn_after_quote': True,  # 🔥 阅后即焚标记
        }
        
        return True, None, order_data
    
    else:
        # 生成Socratic反问
        missing = session.missing_fields()
        reply = SocraticResponder.generate_missing_prompt(missing, session.file_name)
        return False, reply, None


def _is_step_file(path: str) -> bool:
    """检查是否是STEP文件"""
    if not path:
        return False
    ext = path.lower().split('.')[-1] if '.' in path else ''
    return ext in ['step', 'stp', 'stl']


if __name__ == "__main__":
    # 测试
    manager = QuoteSessionManager()
    print("Quote Session Manager initialized")
    print(f"Session directory: {SESSION_DIR}")