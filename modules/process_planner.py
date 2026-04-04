"""
KIMNI v3.0-Plus 制造工艺规划器
功能:
  1. 自动计算毛坯尺寸 (Stock Size Calculation)
  2. 预估毛坯重量 (Weight Estimation)
  3. 生成Mermaid工业流程图 (Process Flow Visualization)

设计原则:
  - 零外部依赖，仅用标准库
  - 2C2G环境内存占用<5MB
  - 计算耗时<0.05s
  - 与knowledge_bridge深度联动
"""

import math
import logging
from typing import Dict, List, Tuple, Optional

logger = logging.getLogger(__name__)


class ProcessPlanner:
    """
    工艺规划器主类
    融合毛坯计算与动态工序编排
    """

    # 尺寸阶梯补偿标准 (单位: mm)
    MARGIN_CONFIG = {
        'small': {'threshold': 50, 'margin': 3.0},    # 尺寸 < 50mm
        'medium': {'threshold': 200, 'margin': 5.0}, # 50mm <= 尺寸 < 200mm
        'large': {'threshold': float('inf'), 'margin': 8.0}  # 尺寸 >= 200mm
    }

    # 难加工材料额外补偿 (K_Risk > 1.1时触发)
    HARD_MATERIAL_EXTRA_MARGIN = 2.0

    # 圆整基准 (mm)
    ROUND_BASE_SMALL = 5   # 尺寸 < 100mm
    ROUND_BASE_LARGE = 10  # 尺寸 >= 100mm

    def __init__(self):
        self.last_calculation = None  # 缓存最后一次计算结果

    def calculate_stock(self, 
                       part_dims: Dict[str, float], 
                       material_kb: Dict) -> Dict:
        """
        计算物理毛坯参数

        Args:
            part_dims: 零件尺寸 {'L': float, 'W': float, 'H': float} (单位mm)
            material_kb: 知识库数据 {K_Risk, reference_density, material_name}

        Returns:
            {
                'dims': "LxWxH",
                'dims_list': [L, W, H],
                'weight': float,  # kg
                'margin': float,  # 单边余量
                'volume': float,  # cm³
                'material': str
            }
        """
        # 输入校验
        required_keys = ['L', 'W', 'H']
        if not all(k in part_dims for k in required_keys):
            # 尝试从其他格式提取
            if 'length' in part_dims:
                part_dims = {
                    'L': part_dims.get('length', part_dims.get('L', 50)),
                    'W': part_dims.get('width', part_dims.get('W', 50)),
                    'H': part_dims.get('height', part_dims.get('H', 20))
                }
            else:
                # 使用默认值
                part_dims = {
                    'L': part_dims.get('L', 50),
                    'W': part_dims.get('W', 50),
                    'H': part_dims.get('H', 20)
                }

        l, w, h = part_dims['L'], part_dims['W'], part_dims['H']
        max_dim = max(l, w, h)

        # 1. 确定基础余量 (根据零件最大尺寸)
        margin = self._get_base_margin(max_dim)

        # 2. 材料特性修正 (难加工材料增加装夹余量)
        k_risk = material_kb.get('K_Risk', 1.0)
        if k_risk > 1.1:
            margin += self.HARD_MATERIAL_EXTRA_MARGIN
            logger.debug(f"Hard material detected (K_Risk={k_risk}), margin adjusted to {margin}")

        # 3. 计算毛坯尺寸并圆整到标准规格
        round_base = self.ROUND_BASE_SMALL if max_dim < 100 else self.ROUND_BASE_LARGE
        stock_dims = [
            self._round_to_standard(d + margin, round_base)
            for d in [l, w, h]
        ]

        # 4. 计算物理参数
        volume_cm3 = (stock_dims[0] * stock_dims[1] * stock_dims[2]) / 1000  # mm³ -> cm³
        density = material_kb.get('density', 2.7)  # g/cm³
        weight_kg = (volume_cm3 * density) / 1000  # g -> kg

        result = {
            'dims': f"{stock_dims[0]}x{stock_dims[1]}x{stock_dims[2]}",
            'dims_list': stock_dims,
            'weight': round(weight_kg, 3),
            'margin': margin,
            'volume': round(volume_cm3, 2),
            'material': material_kb.get('material_name', '未知材料'),
            'k_risk_applied': k_risk > 1.1
        }

        self.last_calculation = result
        return result

    def _get_base_margin(self, max_dim: float) -> float:
        """根据尺寸获取基础余量"""
        for size in ['small', 'medium', 'large']:
            if max_dim < self.MARGIN_CONFIG[size]['threshold']:
                return self.MARGIN_CONFIG[size]['margin']
        return self.MARGIN_CONFIG['large']['margin']

    def _round_to_standard(self, dimension: float, base: int) -> int:
        """
        向上圆整到标准规格
        模拟真实采购场景: 无法购买127mm板材，必须买130mm
        """
        return math.ceil(dimension / base) * base

    def generate_mermaid_flow(self, 
                             part_features: Dict, 
                             material_kb: Dict) -> str:
        """
        基于几何特征和材料特性生成Mermaid流程图

        Args:
            part_features: {
                'is_complex': bool,      # 复杂件标志
                'has_threads': bool,     # 含螺纹孔
                'has_surface': bool,     # 需表面处理
                'surface_req': str,      # 表面处理要求
                'tight_tolerance': bool  # 高精度要求(IT6以下)
            }
            material_kb: 知识库数据

        Returns:
            Mermaid语法的流程图字符串
        """
        mat_name = material_kb.get('material_name', '零件')
        k_time = material_kb.get('K_Time', 1.0)
        k_risk = material_kb.get('K_Risk', 1.0)

        # 工序节点定义 (tag, description, shape)
        # shape: ()=圆角矩形(起止), []=矩形(工序), {}=菱形(检验)
        steps = []

        # 1. 标准起始工序
        steps.append(('Start', '开始', 'circle'))
        steps.append(('Prep', f'下料预备: {mat_name}', 'rect'))
        steps.append(('Rough', '粗加工: 六面开粗', 'rect'))

        # 2. 动态分支A: 难加工材料/高复杂度件 -> 去应力
        if k_time > 1.3 or k_risk > 1.15 or part_features.get('is_complex', False):
            steps.append(('Stress', '时效处理: 消除加工应力', 'rect'))

        # 3. 半精加工 (针对高精度要求)
        if part_features.get('tight_tolerance', False):
            steps.append(('Semi', '半精加工: 预留0.1-0.2mm余量', 'rect'))

        # 4. 精加工主体
        steps.append(('Fine', '精加工: 轮廓及型腔', 'rect'))

        # 5. 动态分支B: 螺纹加工 (独立于精加工保护刀具)
        if part_features.get('has_threads', False):
            steps.append(('Thread', '孔位加工: 钻孔及攻丝', 'rect'))

        # 6. 表面处理
        surf_req = part_features.get('surface_req', '去毛刺')
        if part_features.get('has_surface', True):
            steps.append(('Surface', f'表面处理: {surf_req}', 'rect'))

        # 7. 质量检验
        steps.append(('QC', '品质检测: 精度及RA值', 'diamond'))

        # 8. 终检入库
        steps.append(('FinalQC', '终检入库', 'circle'))

        # 组装Mermaid语法
        return self._assemble_mermaid(steps)

    def _assemble_mermaid(self, steps: List[Tuple]) -> str:
        """将工序列表组装为Mermaid语法"""
        lines = ['graph TD']

        # 定义节点
        for i, (tag, desc, shape) in enumerate(steps):
            if shape == 'circle':
                line = f"    {tag}(( {desc} ))"
            elif shape == 'diamond':
                line = f"    {tag}{{ {desc} }}"
            else:  # rect
                line = f"    {tag}[{desc}]"
            lines.append(line)

            # 添加连接线 (除最后一个节点)
            if i < len(steps) - 1:
                next_tag = steps[i + 1][0]
                lines.append(f"    {tag} --> {next_tag}")

        return "\n".join(lines)

    def plan_execution(self, 
                      part_dims: Dict, 
                      part_features: Dict, 
                      material_kb: Dict) -> Dict:
        """
        一站式工艺规划入口

        Returns:
            {
                'stock_info': {...},      # 毛坯信息
                'process_flow': "...",    # Mermaid代码
                'summary': "...",         # 人类可读摘要
                'recommendations': [...]  # 工艺建议列表
            }
        """
        # 并行计算毛坯和流程图
        stock_info = self.calculate_stock(part_dims, material_kb)
        mermaid_code = self.generate_mermaid_flow(part_features, material_kb)

        # 生成建议
        recommendations = self._generate_recommendations(
            stock_info, material_kb, part_features
        )

        summary = (
            f"建议选用 {stock_info['dims']}mm 标准毛坯，"
            f"预估单件下料重量 {stock_info['weight']}kg，"
            f"包含单边 {stock_info['margin']/2:.1f}mm 加工余量。"
        )

        return {
            'stock_info': stock_info,
            'process_flow': mermaid_code,
            'summary': summary,
            'recommendations': recommendations
        }

    def _generate_recommendations(self, 
                                 stock_info: Dict, 
                                 material_kb: Dict, 
                                 features: Dict) -> List[str]:
        """基于上下文生成工艺建议"""
        recs = []

        # 材料相关建议
        if stock_info.get('k_risk_applied'):
            recs.append(
                f"⚠️ 难加工材料({material_kb.get('material_name')}) detected，"
                f"已自动增加 {self.HARD_MATERIAL_EXTRA_MARGIN}mm 装夹余量以应对加工应力。"
            )

        # 重量相关建议
        if stock_info['weight'] > 5.0:
            recs.append(
                f"📦 毛坯重量({stock_info['weight']}kg)较大，"
                f"建议确认设备工作台承重及装夹方式。"
            )

        # 精度相关建议
        if features.get('tight_tolerance'):
            recs.append(
                "🔍 检测到高精度要求，流程中已插入半精加工工序，"
                "建议预留0.1-0.2mm精加工余量。"
            )

        # 螺纹相关建议
        if features.get('has_threads') and material_kb.get('K_Risk', 1.0) > 1.1:
            recs.append(
                "🔩 难加工材料+螺纹组合 detected，"
                "建议使用挤压丝锥或涂层螺旋槽丝锥，降低断刀风险。"
            )

        return recs


# 便捷接口函数
def quick_plan(part_dims: Dict, 
               material_code: str, 
               features: Optional[Dict] = None) -> Dict:
    """
    快速规划接口（无需手动加载知识库）

    Example:
        result = quick_plan(
            part_dims={'L': 120, 'W': 80, 'H': 25},
            material_code='sus_304',
            features={'has_threads': True, 'is_complex': False}
        )
    """
    import sys
    import os
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if parent_dir not in sys.path:
        sys.path.insert(0, parent_dir)
    
    from modules.knowledge_bridge import get_material_factors

    material_kb = get_material_factors(material_code)
    features = features or {}

    planner = ProcessPlanner()
    return planner.plan_execution(part_dims, features, material_kb)