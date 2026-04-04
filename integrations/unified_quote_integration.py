#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
CNC报价系统 - 全渠道统一集成模块（v2.0 - 苏格拉底+SCPV版）

功能：
1. 苏格拉底探明 - 5参数快速收敛（材料、数量、精度、表面处理、Ra）
2. SCPV协议包装 - S状态+C证据+P追问+V价值
3. 统一调用5000端口API
4. 支持QQ/飞书/钉钉/企微/邮件

版本: v2.0
作者: 海狸 🦫
"""

import re
import os
import sys
import json
import psutil
import requests
import logging
from datetime import datetime
from typing import Dict, Optional, Tuple, List
from dataclasses import dataclass

# 添加美工师傅模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../modules"))
try:
    from artisan_master import polish_output, get_artisan
    ARTISAN_AVAILABLE = True
except ImportError:
    ARTISAN_AVAILABLE = False
    logging.warning("美工师傅模块不可用")

# 添加4模型对抗引擎
try:
    from linear_adversarial_4model import LinearAdversarialEngine
    ADVERSARIAL_AVAILABLE = True
except ImportError:
    ADVERSARIAL_AVAILABLE = False
    logging.warning("4模型对抗引擎不可用")

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("CNCQuoteIntegration")

# ==================== 苏格拉底探明系统 ====================

@dataclass
class SocraticState:
    """苏格拉底探明状态"""
    convergence: float  # 收敛度 (0-1)
    collected: Dict     # 已收集参数
    missing: List[str]  # 缺失参数
    questions: List[str] # 待问问题

class SocraticProbe:
    """苏格拉底探明器 - 5参数快速收敛"""
    
    # 5个关键参数
    REQUIRED_PARAMS = ["material", "quantity", "tolerance", "surface_finish", "ra_value"]
    
    # 参数默认值（当用户未提供时）
    DEFAULT_VALUES = {
        "material": "AL6061",
        "quantity": 1,
        "tolerance": "±0.1mm",
        "surface_finish": "本色",
        "ra_value": "Ra3.2"
    }
    
    # 参数权重（影响收敛度）
    PARAM_WEIGHTS = {
        "material": 0.25,
        "quantity": 0.20,
        "tolerance": 0.20,
        "surface_finish": 0.15,
        "ra_value": 0.20
    }
    
    # 二选一追问模板（SCPV的Probe部分）
    BINARY_QUESTIONS = {
        "material": {
            "options": ["铝合金6061（经济型）", "铝合金7075（高强度）"],
            "reason": "薄壁结构需考虑变形风险",
            "value": "确认后可准确计算成本，避免因材料变更返工"
        },
        "quantity": {
            "options": ["小批量（1-10件）", "中批量（10-100件）"],
            "reason": "批量影响单价",
            "value": "批量越大单价越低，100件可降10%"
        },
        "tolerance": {
            "options": ["标准级±0.1mm", "精密级±0.05mm"],
            "reason": "检测到关键配合面",
            "value": "精密级增加成本15%，但质量更稳定"
        },
        "surface_finish": {
            "options": ["本色（经济）", "阳极氧化（美观）"],
            "reason": "外观要求",
            "value": "阳极氧化增加成本50元，提升耐腐蚀性"
        },
        "ra_value": {
            "options": ["Ra3.2（标准）", "Ra1.6（精密）"],
            "reason": "光洁度要求",
            "value": "Ra1.6增加研磨工序，成本+20%"
        }
    }
    
    def __init__(self):
        logger.info("苏格拉底探明器初始化完成")
    
    def analyze(self, text: str) -> SocraticState:
        """分析用户输入，计算收敛度"""
        collected = self._extract_params(text)
        missing = self._detect_missing(collected)
        convergence = self._calculate_convergence(collected)
        questions = self._generate_questions(missing)
        
        return SocraticState(
            convergence=convergence,
            collected=collected,
            missing=missing,
            questions=questions
        )
    
    def _extract_params(self, text: str) -> Dict:
        """从文本提取参数"""
        params = {}
        
        # 提取材料
        materials = {
            "铝": "AL6061", "铝合金": "AL6061", "6061": "AL6061", "7075": "AL7075",
            "不锈钢": "SUS304", "304": "SUS304", "316": "SUS316",
            "钢": "45#", "钛": "TC4", "铜": "H59"
        }
        for kw, mat in materials.items():
            if kw in text:
                params["material"] = mat
                break
        
        # 提取数量
        qty_match = re.search(r'(\d+)\s*[件个只套]', text)
        if qty_match:
            params["quantity"] = int(qty_match.group(1))
        
        # 提取公差
        if "精密" in text or "高精度" in text:
            params["tolerance"] = "±0.05mm"
        elif re.search(r'±[\d.]+', text):
            tol_match = re.search(r'±([\d.]+)', text)
            params["tolerance"] = f"±{tol_match.group(1)}mm"
        
        # 提取表面处理
        surfaces = {
            "阳极氧化": "阳极氧化", "阳极": "阳极氧化",
            "镀铬": "镀铬", "镀镍": "镀镍",
            "发黑": "发黑", "喷砂": "喷砂", "抛光": "抛光"
        }
        for kw, surf in surfaces.items():
            if kw in text:
                params["surface_finish"] = surf
                break
        
        # 提取Ra值
        ra_match = re.search(r'[Rr][aA]?[\d.]+', text)
        if ra_match:
            ra_num = re.search(r'[\d.]+', ra_match.group()).group()
            params["ra_value"] = f"Ra{ra_num}"
        
        return params
    
    def _detect_missing(self, collected: Dict) -> List[str]:
        """检测缺失参数"""
        missing = []
        for param in self.REQUIRED_PARAMS:
            if param not in collected:
                missing.append(param)
        return missing
    
    def _calculate_convergence(self, collected: Dict) -> float:
        """计算收敛度"""
        total = 0.0
        for param, weight in self.PARAM_WEIGHTS.items():
            if param in collected:
                total += weight
        return total
    
    def _generate_questions(self, missing: List[str]) -> List[str]:
        """生成SCPV格式的追问"""
        questions = []
        for param in missing[:2]:  # 每次最多问2个
            if param in self.BINARY_QUESTIONS:
                q = self.BINARY_QUESTIONS[param]
                question = f"针对【{param}】，由于{q['reason']}，你选择【{q['options'][0]}】还是【{q['options'][1]}】？确认后{q['value']}"
                questions.append(question)
        return questions


# ==================== SCPV包装系统 ====================

def generate_signal() -> str:
    """生成S状态信号"""
    mem = psutil.virtual_memory()
    time = datetime.now().strftime("%H:%M")
    return f"[状态: 内存: {mem.percent}% | 时间: {time}]"

def generate_context(skill: str, findings: str) -> str:
    """生成C Skill证据"""
    return f"根据 {skill} 分析，{findings}"

def generate_probe(questions: List[str]) -> str:
    """生成P精准追问"""
    if not questions:
        return ""
    return "\n".join(questions)

def generate_value(cost_delta: float = 0, time_delta: int = 0) -> str:
    """生成V价值锚点"""
    parts = []
    if cost_delta > 0:
        parts.append(f"预计节省约{cost_delta}元")
    elif cost_delta < 0:
        parts.append(f"预计增加约{abs(cost_delta)}元")
    if time_delta > 0:
        parts.append(f"缩短{time_delta}小时")
    elif time_delta < 0:
        parts.append(f"延长{abs(time_delta)}小时")
    if not parts:
        return "确认后将提高报价准确性"
    return "确认后" + "，".join(parts)


# ==================== 配置 ====================

# 5000端口API配置
QUOTE_API_URL = "http://localhost:5000/api/quote/manual"
QUOTE_API_TOKEN = "cnc_2026_secure_token_x9k2m"
QUOTE_API_TIMEOUT = 30

# 正则匹配规则
QUOTE_TRIGGERS = [
    r"报价",
    r"多少钱",
    r"询价",
    r"交期",
    r"交货期",
    r"估价",
    r"算价",
    r"加工费",
    r"制造.*报价",
    r"零件.*价格",
    r"CNC.*报价",
    r"数控.*价格",
    r"机加工.*费用",
]

# 编译正则
QUOTE_PATTERN = re.compile("|".join(QUOTE_TRIGGERS), re.IGNORECASE)


class CNCQuoteIntegrator:
    """CNC报价统一集成器"""
    
    def __init__(self):
        self.api_url = QUOTE_API_URL
        self.api_token = QUOTE_API_TOKEN
        self.timeout = QUOTE_API_TIMEOUT
        logger.info("CNC报价集成器初始化完成")
    
    def is_quote_request(self, text: str) -> bool:
        """判断是否为报价请求"""
        if not text:
            return False
        return bool(QUOTE_PATTERN.search(text))
    
    def extract_params(self, text: str) -> Dict:
        """从文本中提取报价参数"""
        params = {
            "quantity": 1,
            "material": "AL6061",  # 默认铝合金6061
            "tolerance": "普通",
            "surface_finish": "本色",
            "process": "CNC 加工",
            "part_name": "自动识别",
            "ra_value": "Ra3.2",  # 默认表面粗糙度
            "weight_g": 100,  # 默认重量（估算）
        }
        
        # 提取数量
        qty_match = re.search(r'(\d+)\s*[件个只套]', text)
        if qty_match:
            params["quantity"] = int(qty_match.group(1))
        
        # 提取材料
        materials = {
            "铝": "AL6061",
            "铝合金": "AL6061",
            "6061": "AL6061",
            "7075": "AL7075",
            "不锈钢": "SUS304",
            "304": "SUS304",
            "316": "SUS316",
            "钢": "45#",
            "钛": "TC4",
            "钛合金": "TC4",
            "铜": "H59",
            "黄铜": "H59",
        }
        for keyword, material in materials.items():
            if keyword in text:
                params["material"] = material
                break
        
        # 提取公差
        if "精密" in text or "高精度" in text:
            params["tolerance"] = "精密"
        elif "超精密" in text:
            params["tolerance"] = "超精密"
        
        # 提取表面处理
        if "阳极氧化" in text:
            if "黑" in text:
                params["surface_finish"] = "阳极氧化黑色"
            else:
                params["surface_finish"] = "阳极氧化本色"
        elif "镀铬" in text:
            params["surface_finish"] = "镀铬"
        elif "镀镍" in text:
            params["surface_finish"] = "镀镍"
        elif "发黑" in text:
            params["surface_finish"] = "发黑"
        elif "喷砂" in text:
            params["surface_finish"] = "喷砂"
        elif "抛光" in text:
            params["surface_finish"] = "抛光"
        
        return params
    
    def call_quote_api(self, params: Dict) -> Dict:
        """调用5000端口报价API"""
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }
        
        try:
            logger.info(f"调用报价API: {params}")
            response = requests.post(
                self.api_url,
                headers=headers,
                json=params,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"报价成功: {result.get('data', {}).get('total_price', 'N/A')}")
                return result
            else:
                logger.error(f"报价API失败: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "error": f"API错误: {response.status_code}"
                }
        except requests.exceptions.Timeout:
            logger.error("报价API超时")
            return {"success": False, "error": "API超时"}
        except Exception as e:
            logger.error(f"报价API异常: {e}")
            return {"success": False, "error": str(e)}
    
    def process_quote_request(self, text: str, channel: str = "unknown") -> Optional[Dict]:
        """处理报价请求"""
        # 1. 判断是否报价请求
        if not self.is_quote_request(text):
            return None
        
        logger.info(f"[{channel}] 检测到报价请求: {text[:50]}...")
        
        # 2. 提取参数
        params = self.extract_params(text)
        params["source_channel"] = channel
        
        # 3. 调用API
        result = self.call_quote_api(params)
        
        if result.get("success"):
            # 4. 格式化输出
            # API返回结构: {"success": true, "input": {...}, "result": {...}}
            # 需要合并input和result
            quote_data = {
                "input": result.get("input", {}),
                "result": result.get("result", result.get("data", {}))
            }
            
            # 🔥 4模型辩论验证（可选）
            if ADVERSARIAL_AVAILABLE:
                logger.info("🔥 启动4模型辩论验证...")
                try:
                    engine = LinearAdversarialEngine()
                    r = quote_data["result"]
                    i = quote_data["input"]
                    debate_result = engine.run_linear_debate(
                        topic=f"验证报价: {r.get('total_price', 0)}元，材料{i.get('material', '未知')}，数量{i.get('quantity', 1)}件"
                    )
                    if debate_result.get("success"):
                        convergence = debate_result.get("convergence", 0)
                        logger.info(f"✅ 4模型辩论完成，收敛度: {convergence:.2f}")
                        quote_data["debate_validation"] = {
                            "convergence": convergence,
                            "duration": debate_result.get("duration_seconds", 0),
                            "final_output": debate_result.get("final_output", "")
                        }
                except Exception as e:
                    logger.warning(f"4模型辩论异常: {e}")
            
            return self.format_quote_result(quote_data)
        else:
            return {
                "success": False,
                "error": result.get("error", "未知错误"),
                "message": f"报价计算失败: {result.get('error', '未知错误')}"
            }
    
    def format_quote_result(self, data: Dict) -> Dict:
        """格式化报价结果"""
        if not data:
            return {"success": False, "error": "无数据"}
        
        # 从API输入数据获取（data可能是result，需从input取）
        input_data = data.get("input", {})
        result_data = data.get("result", data)
        
        # 计算单价
        total_price = result_data.get("total_price", 0)
        quantity = input_data.get("quantity", data.get("quantity", 1))
        unit_price = total_price / quantity if quantity > 0 else 0
        
        # 原始输出
        raw_message = f"""
📊 报价完成！

🏷️ 订单号: {result_data.get('order_id', 'N/A')}
🔩 材料: {input_data.get('material', data.get('material', '未知'))}
🔢 数量: {quantity} 件
🎨 表面处理: {result_data.get('surface_type', '本色')}

💰 单价: ¥{unit_price:.2f}
💰 总价: ¥{total_price:.2f}
📅 交期: 7 工作日

📋 成本明细:
- 材料费: ¥{result_data.get('material_cost', 0):.2f}
- 加工费: ¥{result_data.get('machining_cost', 0):.2f}
- 表面处理: ¥{result_data.get('surface_cost', 0):.2f}

⚠️ 置信度: {result_data.get('confidence', 0)*100:.1f}%
""".strip()
        
        # 🎨 美工师傅优化
        if ARTISAN_AVAILABLE:
            logger.info("🎨 美工师傅开始优化输出...")
            polished_message = polish_output(raw_message, data)
        else:
            polished_message = raw_message
        
        return {
            "success": True,
            "data": {
                "part_name": data.get("part_name", "未知"),
                "quantity": data.get("quantity", 1),
                "material": data.get("material", "未知"),
                "tolerance": data.get("tolerance", "普通"),
                "surface_finish": data.get("surface_finish", "本色"),
                "unit_price": data.get("unit_price", 0),
                "total_price": data.get("total_price", 0),
                "lead_time_days": data.get("lead_time_days", 7),
                "material_cost": data.get("material_cost", 0),
                "machining_cost": data.get("machining_cost", 0),
                "surface_cost": data.get("surface_cost", 0),
            },
            "message": polished_message,
            "raw_message": raw_message  # 保留原始版本
        }


# ==================== 快速调用接口 ====================

def quick_quote(text: str, channel: str = "unknown") -> Optional[Dict]:
    """快速报价接口 - 供各通道调用"""
    integrator = CNCQuoteIntegrator()
    return integrator.process_quote_request(text, channel)


def is_quote(text: str) -> bool:
    """判断是否为报价请求"""
    return CNCQuoteIntegrator().is_quote_request(text)


# ==================== 测试 ====================

if __name__ == "__main__":
    # 测试正则匹配
    test_texts = [
        "这个零件多少钱",
        "帮我报价",
        "不锈钢10件询价",
        "铝合金50个精密加工费用",
        "交期能多快",
    ]
    
    integrator = CNCQuoteIntegrator()
    
    print("=" * 60)
    print("🧪 CNC报价集成测试")
    print("=" * 60)
    
    for text in test_texts:
        print(f"\n输入: {text}")
        if integrator.is_quote_request(text):
            params = integrator.extract_params(text)
            print(f"  ✅ 匹配成功")
            print(f"  参数: {params}")
        else:
            print(f"  ❌ 不匹配")
    
    print("\n" + "=" * 60)