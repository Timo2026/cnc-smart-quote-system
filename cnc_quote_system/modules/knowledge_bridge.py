"""
KIMNI v3.0-Plus 知识库桥接模块
功能: 解析Markdown知识库，提取结构化补偿因子
设计原则: 正则轻量解析，2C2G环境友好，无外部依赖
"""

import re
import os
import logging
from typing import Dict, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)


class KnowledgeBridge:
    """
    Markdown知识库解析器
    单例模式管理，确保2C2G环境下内存效率
    """
    _instance = None
    _cache = {}

    def __new__(cls, kb_path: str = "config/kb"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.kb_path = kb_path
            cls._instance._load_index()
        return cls._instance

    def _load_index(self):
        """建立材料代码到文件名的映射索引"""
        self.index = {}
        if not os.path.exists(self.kb_path):
            logger.warning(f"Knowledge base path not found: {self.kb_path}")
            return

        for filename in os.listdir(self.kb_path):
            if filename.endswith('.md'):
                code = filename.replace('.md', '')
                self.index[code] = os.path.join(self.kb_path, filename)

        logger.info(f"Knowledge base indexed: {len(self.index)} materials")

    @lru_cache(maxsize=32)  # LRU缓存，控制内存占用
    def load_material(self, material_code: str) -> Dict:
        """
        加载指定材料的知识库数据

        Args:
            material_code: 材料代码，如 'al_6061', 'sus_304'

        Returns:
            结构化字典，包含所有补偿因子
        """
        material_code = material_code.lower().replace(' ', '_')

        if material_code not in self.index:
            logger.warning(f"Material {material_code} not found in KB, using default")
            return self._default_material()

        filepath = self.index[material_code]

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            return self._parse_markdown(content, material_code)
        except Exception as e:
            logger.error(f"Failed to parse {filepath}: {e}")
            return self._default_material()

    def _parse_markdown(self, content: str, code: str) -> Dict:
        """
        轻量级Markdown解析器
        提取关键字段: 密度、K_Time、K_Risk、刀具损耗
        """
        result = {
            'material_code': code,
            'material_name': self._extract_field(content, r'材料名称\*?\*?[:\s]+\s*(.+)'),
            'reference_density': self._extract_float(content, r'参考密度\*?\*?[:\s]+\s*(\d+\.?\d*)'),
            'K_Time': self._extract_float(content, r'\(K_Time\)\*?\*?[:\s]+\s*(\d+\.?\d*)'),
            'K_Risk': self._extract_float(content, r'\(K_Risk\)\*?\*?[:\s]+\s*(\d+\.?\d*)'),
            'tool_wear_cost': self._extract_float(content, r'刀具损耗附加费\*?\*?[:\s]+\s*(\d+\.?\d*)'),
            'hardness': self._extract_field(content, r'硬度等级\*?\*?[:\s]+\s*(.+)'),
        }

        # 设置默认值确保计算安全
        result.setdefault('K_Time', 1.0)
        result.setdefault('K_Risk', 1.0)
        result.setdefault('reference_density', 2.7)
        result.setdefault('tool_wear_cost', 0.0)

        return result

    def _extract_field(self, content: str, pattern: str) -> str:
        """正则提取字符串字段"""
        match = re.search(pattern, content, re.IGNORECASE)
        return match.group(1).strip() if match else ""

    def _extract_float(self, content: str, pattern: str) -> float:
        """正则提取数值字段"""
        match = re.search(pattern, content, re.IGNORECASE)
        return float(match.group(1)) if match else 0.0

    def _default_material(self) -> Dict:
        """默认材料参数（45#钢基准）"""
        return {
            'material_code': 'default',
            'material_name': '默认材料(45#钢基准)',
            'reference_density': 7.85,
            'K_Time': 1.0,
            'K_Risk': 1.0,
            'tool_wear_cost': 0.0,
            'hardness': 'HB 200'
        }

    def get_compensation_factors(self, material_code: str) -> Dict:
        """
        快速获取补偿因子（供quote_engine调用）

        Returns:
            {K_Time, K_Risk, density, tool_cost}
        """
        data = self.load_material(material_code)
        return {
            'K_Time': data['K_Time'],
            'K_Risk': data['K_Risk'],
            'density': data['reference_density'],
            'tool_cost_per_hour': data['tool_wear_cost'],
            'material_name': data['material_name']
        }

    def resolve_material_code(self, material_input: str) -> str:
        """
        将用户输入的材料名称转换为标准代码
        
        支持多种输入格式:
        - "铝合金 6061" -> "al_6061"
        - "304不锈钢" -> "sus_304"
        - "45#钢" -> "steel_45"
        """
        if not material_input:
            return 'default'
        
        material_lower = material_input.lower().replace(' ', '_').replace('-', '_')
        
        # 映射表
        mappings = {
            # 铝合金
            'al_6061': 'al_6061',
            '6061': 'al_6061',
            '铝6061': 'al_6061',
            '铝合金6061': 'al_6061',
            'al6061': 'al_6061',
            'ld30': 'al_6061',
            'al_5052': 'al_5052',
            '5052': 'al_5052',
            'al_7075': 'al_7075',
            '7075': 'al_7075',
            # 不锈钢
            'sus_304': 'sus_304',
            '304': 'sus_304',
            '304不锈钢': 'sus_304',
            'sus304': 'sus_304',
            '0cr18ni9': 'sus_304',
            'sus_316': 'sus_316',
            '316': 'sus_316',
            '316l': 'sus_316',
            # 碳钢
            'steel_45': 'steel_45',
            '45#钢': 'steel_45',
            '45号钢': 'steel_45',
            '45钢': 'steel_45',
            '45#': 'steel_45',
            # 钛合金
            'ti_6al4v': 'ti_6al4v',
            'tc4': 'ti_6al4v',
            '钛合金': 'ti_6al4v',
            'ti6al4v': 'ti_6al4v',
            # 黄铜
            'brass_h59': 'brass_h59',
            'h59': 'brass_h59',
            '黄铜': 'brass_h59',
            'h62': 'brass_h59',
            # 紫铜
            'copper_t2': 'copper_t2',
            't2': 'copper_t2',
            '紫铜': 'copper_t2',
            # 工程塑料
            'abs': 'abs',
            'pom': 'pom',
            'pa66': 'pa66',
            '尼龙': 'pa66',
            'nylon': 'pa66',
        }
        
        for key, code in mappings.items():
            if key in material_lower:
                return code
        
        # 模糊匹配
        if '铝' in material_input or 'al' in material_lower:
            return 'al_6061'
        if '不锈钢' in material_input or '304' in material_input or 'sus' in material_lower:
            return 'sus_304'
        if '45' in material_input or '碳钢' in material_input:
            return 'steel_45'
        
        return 'default'


# 全局单例接口
def get_kb_bridge(kb_path: str = "config/kb") -> KnowledgeBridge:
    """获取知识库桥接器单例"""
    return KnowledgeBridge(kb_path)


def get_material_factors(material_code: str) -> Dict:
    """快捷函数: 获取材料补偿因子"""
    bridge = get_kb_bridge()
    return bridge.get_compensation_factors(material_code)


def resolve_material(material_input: str) -> str:
    """快捷函数: 解析材料代码"""
    bridge = get_kb_bridge()
    return bridge.resolve_material_code(material_input)