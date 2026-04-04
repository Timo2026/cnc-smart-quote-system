#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
PDF 图纸解析模块 - 混合智能模式

架构：
- 本地轻量解析（pdfplumber + pytesseract）
- 通用多模态 API（通义千问 VL）
- 智能路由（根据图纸复杂度选择策略）
- 缓存机制（避免重复解析）
"""

import os
import re
import json
import logging
import hashlib
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from collections import OrderedDict

# PDF 处理
import pdfplumber
from PIL import Image

# OCR
import pytesseract

# 多模态 API
try:
    import dashscope
    from dashscope import MultiModalConversation
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False

logger = logging.getLogger(__name__)


# ============== 缓存配置 ==============
CACHE_CONFIG = {
    'enabled': True,
    'max_size': 100,           # 最多缓存100条
    'ttl_seconds': 86400,      # 缓存过期时间：24小时
    'cache_file': '/tmp/pdf_parse_cache.json'
}


class ParseCache:
    """PDF 解析缓存（LRU + TTL）"""
    
    def __init__(self, max_size: int = 100, ttl_seconds: int = 86400, cache_file: str = None):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache_file = cache_file or CACHE_CONFIG['cache_file']
        self._cache: OrderedDict = OrderedDict()
        self._load_cache()
    
    def _load_cache(self):
        """从文件加载缓存"""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r') as f:
                    data = json.load(f)
                    self._cache = OrderedDict(data)
                logger.info(f"缓存已加载: {len(self._cache)} 条记录")
            except Exception as e:
                logger.warning(f"加载缓存失败: {e}")
                self._cache = OrderedDict()
    
    def _save_cache(self):
        """保存缓存到文件"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(dict(self._cache), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存缓存失败: {e}")
    
    def _compute_hash(self, file_path: str) -> str:
        """计算文件哈希"""
        hasher = hashlib.md5()
        try:
            with open(file_path, 'rb') as f:
                # 只读取前 1MB 计算哈希（大文件优化）
                chunk = f.read(1024 * 1024)
                hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            logger.warning(f"计算哈希失败: {e}")
            return None
    
    def get(self, file_path: str) -> Optional[dict]:
        """获取缓存"""
        if not CACHE_CONFIG['enabled']:
            return None
        
        file_hash = self._compute_hash(file_path)
        if not file_hash:
            return None
        
        if file_hash in self._cache:
            cached = self._cache[file_hash]
            
            # 检查 TTL
            if time.time() - cached.get('timestamp', 0) > self.ttl_seconds:
                logger.info(f"缓存已过期: {file_hash[:8]}")
                del self._cache[file_hash]
                self._save_cache()
                return None
            
            # 移到最后（LRU）
            self._cache.move_to_end(file_hash)
            logger.info(f"✅ 命中缓存: {file_hash[:8]}")
            return cached.get('result')
        
        return None
    
    def set(self, file_path: str, result: dict):
        """设置缓存"""
        if not CACHE_CONFIG['enabled']:
            return
        
        file_hash = self._compute_hash(file_path)
        if not file_hash:
            return
        
        # LRU 淘汰
        while len(self._cache) >= self.max_size:
            oldest = next(iter(self._cache))
            del self._cache[oldest]
            logger.info(f"LRU 淘汰: {oldest[:8]}")
        
        self._cache[file_hash] = {
            'result': result,
            'timestamp': time.time(),
            'file_path': file_path
        }
        
        self._save_cache()
        logger.info(f"✅ 已缓存: {file_hash[:8]}")
    
    def clear(self):
        """清空缓存"""
        self._cache.clear()
        if os.path.exists(self.cache_file):
            os.remove(self.cache_file)
        logger.info("缓存已清空")
    
    def stats(self) -> dict:
        """缓存统计"""
        return {
            'size': len(self._cache),
            'max_size': self.max_size,
            'ttl_seconds': self.ttl_seconds
        }


# 全局缓存实例
_parse_cache = None

def get_cache() -> ParseCache:
    """获取缓存实例"""
    global _parse_cache
    if _parse_cache is None:
        _parse_cache = ParseCache(
            max_size=CACHE_CONFIG['max_size'],
            ttl_seconds=CACHE_CONFIG['ttl_seconds'],
            cache_file=CACHE_CONFIG['cache_file']
        )
    return _parse_cache


class ParseStrategy(Enum):
    """解析策略"""
    LOCAL = "local"           # 本地轻量解析
    API = "api"               # 通用多模态 API
    PROFESSIONAL = "pro"      # 专业软件（预留）
    FALLBACK = "fallback"     # 降级


@dataclass
class DrawingInfo:
    """图纸信息"""
    # 基本信息（必填）
    material: str = ""           # 材料 🔴 必填
    quantity: int = 1           # 数量
    tolerance: str = ""         # 公差要求
    ra_value: str = ""          # 表面粗糙度 RA值 🔴 必填
    
    # 表面处理
    surface: str = ""           # 表面处理（默认"去毛刺"）
    
    # 几何信息（如果能从图纸提取）
    volume_cm3: float = 0.0     # 体积
    area_dm2: float = 0.0       # 表面积
    
    # 元数据
    drawing_number: str = ""    # 图号
    part_name: str = ""         # 零件名称
    revision: str = ""          # 版本
    
    # 解析信息
    strategy: str = ""          # 使用的策略
    confidence: float = 0.0     # 置信度
    raw_text: str = ""          # 原始文本
    errors: List[str] = None    # 错误列表
    
    # 数据来源追踪
    material_source: str = ""   # 材料来源: pdf/input
    quantity_source: str = ""   # 数量来源
    tolerance_source: str = ""  # 公差来源
    ra_source: str = ""         # RA值来源
    surface_source: str = ""    # 表面处理来源
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    def get_missing_required(self) -> List[str]:
        """获取缺失的必填参数"""
        missing = []
        if not self.material:
            missing.append('材料')
        if not self.ra_value:
            missing.append('RA值(表面粗糙度)')
        return missing


class PDFParser:
    """PDF 图纸解析器"""
    
    def __init__(self, api_key: str = None):
        """
        初始化解析器
        
        Args:
            api_key: 通义千问 API Key（可选）
        """
        self.api_key = api_key or os.environ.get("DASHSCOPE_API_KEY")
        
        if self.api_key and DASHSCOPE_AVAILABLE:
            dashscope.api_key = self.api_key
            logger.info("通义千问 VL API 已配置")
        
        # 材料关键词映射
        self.material_keywords = {
            '铝': ['铝', '铝合金', 'AL', 'aluminum', '6061', '6063', '7075', '5052', 'LY12', 'LY11'],
            '不锈钢': ['不锈钢', 'SUS', '304', '316', '316L', 'stainless', 'sus304', 'sus316'],
            '碳钢': ['碳钢', '45#', '45号钢', 'Q235', 'A3', 'carbon', 'steel'],
            '黄铜': ['黄铜', 'H59', 'H62', 'brass', '铜'],
            '紫铜': ['紫铜', 'T1', 'T2', 'T3', 'copper'],
            '钛合金': ['钛', 'TC4', 'TA1', 'titanium'],
            '工程塑料': ['塑料', 'PEEK', '尼龙', 'POM', 'PTFE', 'ABS', 'plastic'],
        }
        
        # 表面处理关键词
        self.surface_keywords = {
            '阳极氧化': ['阳极氧化', '阳极', '氧化', 'anodize', 'anodic'],
            '镀锌': ['镀锌', '锌', 'galvanize', 'zinc'],
            '镀铬': ['镀铬', '铬', 'chrome', 'chromium'],
            '发黑': ['发黑', '发蓝', '氧化发黑', 'black oxide'],
            '喷砂': ['喷砂', '沙', 'sandblast'],
            '抛光': ['抛光', 'polish', '镜面'],
            '喷涂': ['喷涂', '喷漆', 'paint', 'powder coat'],
            '本色': ['本色', '不处理', 'raw', 'natural'],
        }
        
        # 数量关键词
        self.quantity_patterns = [
            r'数量[：:]\s*(\d+)',
            r'数量\s*(\d+)',
            r'Qty[：:]\s*(\d+)',
            r'qty\s*(\d+)',
            r'(\d+)\s*件',
            r'(\d+)\s*pcs',
            r'(\d+)\s*pieces',
        ]
        
        # 公差关键词
        self.tolerance_patterns = [
            r'公差[：:]\s*([±±][\d.]+)',
            r'(\d+\.\d+)',  # 小数精度暗示公差
            r'ISO\s*2768',
            r'GB/T\s*1804',
        ]
        
        # 表面粗糙度 RA 值关键词 🔴 必填
        self.ra_patterns = [
            r'Ra[：:]\s*([\d.]+)',           # Ra: 1.6
            r'Ra\s*([\d.]+)',                # Ra 1.6
            r'ra[：:]\s*([\d.]+)',           # ra: 1.6
            r'粗糙度[：:]\s*Ra\s*([\d.]+)',   # 粗糙度: Ra 1.6
            r'表面粗糙度[：:]\s*Ra\s*([\d.]+)', # 表面粗糙度: Ra 1.6
            r'▽▽\s*Ra?\s*([\d.]+)',          # 图纸符号 ▽▽ 1.6
            r'▽\s*Ra?\s*([\d.]+)',           # 图纸符号 ▽ 1.6
            r'R[aa]\s*=\s*([\d.]+)',         # Ra = 1.6
        ]
        
        # 默认表面处理
        self.default_surface = "去毛刺"
    
    def analyze_complexity(self, pdf_path: str) -> Tuple[int, dict]:
        """
        分析图纸复杂度
        
        Returns:
            (复杂度分数 1-10, 分析详情)
        """
        score = 1
        details = {
            'page_count': 0,
            'has_images': False,
            'text_length': 0,
            'has_tables': False,
            'has_symbols': False,
        }
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                details['page_count'] = len(pdf.pages)
                
                # 检查第一页
                first_page = pdf.pages[0]
                
                # 提取文本
                text = first_page.extract_text() or ""
                details['text_length'] = len(text)
                
                # 检查图片
                images = first_page.images
                details['has_images'] = len(images) > 0
                
                # 检查表格
                tables = first_page.extract_tables()
                details['has_tables'] = len(tables) > 0
                
                # 检查特殊符号
                symbol_patterns = ['Ø', '±', '°', '∇', '⊥', '∥', '⌖', '◎', '○', '□']
                details['has_symbols'] = any(s in text for s in symbol_patterns)
                
                # 计算复杂度分数
                if details['page_count'] > 1:
                    score += 2
                if details['has_images']:
                    score += 2
                if details['text_length'] > 1000:
                    score += 1
                if details['has_tables']:
                    score += 1
                if details['has_symbols']:
                    score += 3
                
                score = min(score, 10)
                
        except Exception as e:
            logger.error(f"分析图纸复杂度失败: {e}")
        
        return score, details
    
    def select_strategy(self, complexity_score: int, details: dict) -> ParseStrategy:
        """
        选择解析策略
        
        规则：
        - 复杂度 1-3: 本地解析（简单文字+表格）
        - 复杂度 4-7: 通用 API（中等复杂）
        - 复杂度 8-10: 专业软件（高复杂，预留）
        """
        if complexity_score <= 3:
            return ParseStrategy.LOCAL
        elif complexity_score <= 7:
            return ParseStrategy.API
        else:
            return ParseStrategy.PROFESSIONAL
    
    def parse_local(self, pdf_path: str) -> DrawingInfo:
        """
        本地解析（轻量级）
        
        使用 pdfplumber 提取文本和表格
        """
        info = DrawingInfo(strategy="local")
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                all_text = ""
                
                for page in pdf.pages:
                    # 提取文本
                    text = page.extract_text() or ""
                    all_text += text + "\n"
                    
                    # 提取表格
                    tables = page.extract_tables()
                    for table in tables:
                        for row in table:
                            all_text += " ".join(str(cell) for cell in row if cell) + "\n"
                
                info.raw_text = all_text
                
                # 提取材料 🔴 必填
                info.material = self._extract_material(all_text)
                if info.material:
                    info.material_source = "pdf"
                
                # 提取数量
                info.quantity = self._extract_quantity(all_text)
                if info.quantity > 1:
                    info.quantity_source = "pdf"
                
                # 提取表面处理（默认"去毛刺"）
                info.surface = self._extract_surface(all_text)
                if info.surface:
                    info.surface_source = "pdf"
                else:
                    info.surface = self.default_surface  # 默认"去毛刺"
                    info.surface_source = "default"
                
                # 提取公差
                info.tolerance = self._extract_tolerance(all_text)
                if info.tolerance:
                    info.tolerance_source = "pdf"
                else:
                    info.tolerance = "普通"  # 默认公差
                    info.tolerance_source = "default"
                
                # 提取 RA 值 🔴 必填
                info.ra_value = self._extract_ra(all_text)
                if info.ra_value:
                    info.ra_source = "pdf"
                
                # 计算置信度
                info.confidence = self._calculate_confidence(info)
                
        except Exception as e:
            info.errors.append(f"本地解析失败: {str(e)}")
            logger.error(f"本地解析失败: {e}")
        
        return info
    
    def parse_with_api(self, pdf_path: str) -> DrawingInfo:
        """
        使用多模态 API 解析
        
        调用通义千问 VL (通过 OpenAI 兼容接口)
        """
        info = DrawingInfo(strategy="api")
        
        try:
            from openai import OpenAI
            
            # 使用 DashScope Coding API
            api_key = self.api_key or os.environ.get("DASHSCOPE_API_KEY")
            if not api_key:
                info.errors.append("API Key 未配置")
                return info
            
            client = OpenAI(
                api_key=api_key,
                base_url='https://coding.dashscope.aliyuncs.com/v1'
            )
            
            # 将 PDF 转换为图片
            images = self._pdf_to_images(pdf_path)
            
            if not images:
                info.errors.append("PDF 转图片失败")
                return info
            
            # 构建消息
            prompt = """请分析这张工程图纸，提取以下信息：
1. 材料：如铝6061、不锈钢304等
2. 数量：图纸标注的加工数量
3. 表面处理：如阳极氧化、镀锌等
4. 公差要求：如±0.1、ISO2768等
5. 零件名称和图号

请以JSON格式返回：
{"material": "xxx", "quantity": 数字, "surface": "xxx", "tolerance": "xxx", "part_name": "xxx", "drawing_number": "xxx"}"""

            # 调用多模态模型
            response = client.chat.completions.create(
                model='qwen3.5-plus',
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": images[0]}}
                        ]
                    }
                ],
                max_tokens=500
            )
            
            if response.choices:
                result_text = response.choices[0].message.content
                info.raw_text = result_text
                
                # 解析 JSON
                try:
                    # 提取 JSON 部分
                    json_match = re.search(r'\{[^}]+\}', result_text)
                    if json_match:
                        data = json.loads(json_match.group())
                        info.material = data.get('material', '')
                        info.quantity = int(data.get('quantity', 1))
                        info.surface = data.get('surface', '')
                        info.tolerance = data.get('tolerance', '')
                        info.part_name = data.get('part_name', '')
                        info.drawing_number = data.get('drawing_number', '')
                        info.confidence = 0.9
                except json.JSONDecodeError:
                    info.errors.append("API 返回 JSON 解析失败")
                    # 尝试从文本中提取
                    info.material = self._extract_material(result_text)
                    info.quantity = self._extract_quantity(result_text)
                    info.surface = self._extract_surface(result_text)
                    info.confidence = 0.6
            else:
                info.errors.append("API 未返回结果")
                
        except Exception as e:
            info.errors.append(f"API 解析失败: {str(e)}")
            logger.error(f"API 解析失败: {e}")
        
        return info
    
    def parse(self, pdf_path: str, force_strategy: ParseStrategy = None, use_cache: bool = True) -> DrawingInfo:
        """
        解析 PDF 图纸（主入口）
        
        Args:
            pdf_path: PDF 文件路径
            force_strategy: 强制使用指定策略（可选）
            use_cache: 是否使用缓存（默认开启）
        
        Returns:
            DrawingInfo 解析结果
        """
        if not os.path.exists(pdf_path):
            return DrawingInfo(errors=[f"文件不存在: {pdf_path}"])
        
        # ========== 缓存检查 ==========
        if use_cache and CACHE_CONFIG['enabled']:
            cache = get_cache()
            cached_result = cache.get(pdf_path)
            if cached_result:
                logger.info(f"✅ 使用缓存结果: {pdf_path}")
                return DrawingInfo(**cached_result)
        
        # 选择策略
        if force_strategy:
            strategy = force_strategy
        else:
            complexity, details = self.analyze_complexity(pdf_path)
            strategy = self.select_strategy(complexity, details)
            logger.info(f"图纸复杂度: {complexity}, 选择策略: {strategy.value}")
        
        # 执行解析 - 优先尝试本地解析
        if strategy == ParseStrategy.LOCAL:
            info = self.parse_local(pdf_path)
            
            # 置信度低时降级到 API
            if info.confidence < 0.5 and self.api_key:
                logger.info("本地解析置信度低，降级到 API")
                api_info = self.parse_with_api(pdf_path)
                if api_info.confidence > info.confidence:
                    info = api_info
            
        elif strategy == ParseStrategy.API:
            # 强制使用 API，直接调用
            info = self.parse_with_api(pdf_path)
            
        elif strategy == ParseStrategy.PROFESSIONAL:
            # 预留：专业软件接口
            info = DrawingInfo(strategy="professional")
            info.errors.append("专业软件接口未实现，尝试其他方式")
            info = self.parse_with_api(pdf_path)
        else:
            info = DrawingInfo(errors=["未知策略"])
        
        # ========== 缓存结果 ==========
        if use_cache and CACHE_CONFIG['enabled'] and info.confidence > 0.5:
            cache = get_cache()
            cache.set(pdf_path, info.to_dict())
        
        return info
    
    # ========== 辅助方法 ==========
    
    def _extract_material(self, text: str) -> str:
        """提取材料"""
        for material, keywords in self.material_keywords.items():
            for kw in keywords:
                if kw.lower() in text.lower():
                    # 尝试获取更具体的牌号
                    if '6061' in text.upper():
                        return '铝6061'
                    elif '7075' in text.upper():
                        return '铝7075'
                    elif '304' in text:
                        return '不锈钢304'
                    elif '316' in text:
                        return '不锈钢316'
                    return material
        return ""
    
    def _extract_quantity(self, text: str) -> int:
        """提取数量"""
        for pattern in self.quantity_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return int(match.group(1))
        return 1
    
    def _extract_surface(self, text: str) -> str:
        """提取表面处理"""
        for surface, keywords in self.surface_keywords.items():
            for kw in keywords:
                if kw.lower() in text.lower():
                    return surface
        return ""
    
    def _extract_tolerance(self, text: str) -> str:
        """提取公差"""
        for pattern in self.tolerance_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)
        return ""
    
    def _extract_ra(self, text: str) -> str:
        """提取表面粗糙度 RA 值 🔴 必填参数"""
        for pattern in self.ra_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                ra_value = match.group(1)
                # 标准化 RA 值格式
                return f"Ra{ra_value}"
        return ""
    
    def _calculate_confidence(self, info: DrawingInfo) -> float:
        """计算置信度"""
        score = 0.0
        
        if info.material:
            score += 0.25
        if info.quantity and info.quantity > 0:
            score += 0.15
        if info.surface:
            score += 0.15
        if info.tolerance:
            score += 0.1
        if info.ra_value:
            score += 0.2  # RA 值权重较高
        if info.raw_text and len(info.raw_text) > 100:
            score += 0.15
        
        return min(score, 1.0)
    
    def _pdf_to_images(self, pdf_path: str) -> List[str]:
        """将 PDF 转换为图片（返回 base64）"""
        images = []
        
        try:
            import base64
            from io import BytesIO
            
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages[:1]:  # 只处理第一页
                    # 获取页面尺寸
                    width = page.width
                    height = page.height
                    
                    # 渲染为图片
                    im = page.to_image(resolution=150)
                    pil_image = im.original
                    
                    # 转换为 base64
                    buffer = BytesIO()
                    pil_image.save(buffer, format='PNG')
                    img_base64 = base64.b64encode(buffer.getvalue()).decode()
                    
                    images.append(f"data:image/png;base64,{img_base64}")
                    
        except Exception as e:
            logger.error(f"PDF 转图片失败: {e}")
        
        return images


# ========== 便捷函数 ==========

def parse_pdf(pdf_path: str, api_key: str = None, use_cache: bool = True) -> DrawingInfo:
    """
    解析 PDF 图纸（便捷函数）
    
    Args:
        pdf_path: PDF 文件路径
        api_key: 通义千问 API Key（可选）
        use_cache: 是否使用缓存（默认开启）
    
    Returns:
        DrawingInfo 解析结果
    """
    parser = PDFParser(api_key)
    return parser.parse(pdf_path, use_cache=use_cache)


def clear_cache():
    """清空解析缓存"""
    cache = get_cache()
    cache.clear()


def cache_stats() -> dict:
    """获取缓存统计"""
    cache = get_cache()
    return cache.stats()


if __name__ == "__main__":
    # 测试
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python pdf_parser.py <pdf_file>")
        sys.exit(1)
    
    result = parse_pdf(sys.argv[1])
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))