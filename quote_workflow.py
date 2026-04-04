#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价工作流管理器
管理报价后的自动化流程

作者: 海狸 🦫
"""

import os
import sys
from datetime import datetime
from typing import Dict, Optional

# 添加模块路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.quote_pdf_generator import QuotePDFGenerator
from modules.quote_xlsx_generator import QuoteXLSXGenerator
from modules.quote_email_sender import QuoteEmailSender


class QuoteWorkflow:
    """报价工作流管理器"""
    
    def __init__(self, output_dir: str = None):
        """
        初始化工作流
        
        Args:
            output_dir: 输出目录
        """
        self.output_dir = output_dir or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 'output'
        )
        
        self.pdf_generator = QuotePDFGenerator()
        self.xlsx_generator = QuoteXLSXGenerator()
        self.email_sender = QuoteEmailSender()
        
        # 确保输出目录存在
        os.makedirs(os.path.join(self.output_dir, 'pdf'), exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, 'xlsx'), exist_ok=True)
    
    def process_quote(self, quote_result: dict) -> dict:
        """
        处理报价结果，自动生成PDF和XLSX
        
        Args:
            quote_result: 报价结果
            
        Returns:
            包含文件路径的结果
        """
        order_id = quote_result.get('order_id', f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}")
        
        # 生成文件路径
        pdf_path = os.path.join(self.output_dir, 'pdf', f"{order_id}.pdf")
        xlsx_path = os.path.join(self.output_dir, 'xlsx', f"{order_id}.xlsx")
        
        # 生成PDF
        try:
            self.pdf_generator.generate(quote_result, pdf_path)
            pdf_success = True
        except Exception as e:
            print(f"PDF生成失败: {e}")
            pdf_success = False
            pdf_path = None
        
        # 生成XLSX
        try:
            self.xlsx_generator.generate(quote_result, xlsx_path)
            xlsx_success = True
        except Exception as e:
            print(f"XLSX生成失败: {e}")
            xlsx_success = False
            xlsx_path = None
        
        return {
            'order_id': order_id,
            'pdf_path': pdf_path if pdf_success else None,
            'xlsx_path': xlsx_path if xlsx_success else None,
            'pdf_success': pdf_success,
            'xlsx_success': xlsx_success
        }
    
    def send_email(self, to_email: str, quote_result: dict,
                   pdf_path: str = None, xlsx_path: str = None) -> dict:
        """
        发送报价单到邮箱
        
        Args:
            to_email: 目标邮箱
            quote_result: 报价结果
            pdf_path: PDF路径
            xlsx_path: XLSX路径
            
        Returns:
            发送结果
        """
        return self.email_sender.send(to_email, quote_result, pdf_path, xlsx_path)
    
    def get_qq_message(self, quote_result: dict, workflow_result: dict) -> str:
        """
        生成QQ消息（包含文件标签）
        
        Args:
            quote_result: 报价结果
            workflow_result: 工作流结果
            
        Returns:
            QQ消息文本
        """
        order_id = workflow_result.get('order_id', quote_result.get('order_id', 'N/A'))
        total_price = quote_result.get('total_price', 0)
        quantity = quote_result.get('quantity', 1)
        lead_time = quote_result.get('lead_time_days', 3)
        
        lines = [
            "💰 报价完成！",
            "",
            f"📋 订单号: {order_id}",
            f"💵 总价: ¥{total_price:.2f}",
            f"📦 数量: {quantity}件",
            f"⏱️ 交期: {lead_time}个工作日",
            "",
            "📎 报价单下载："
        ]
        
        # 添加PDF文件
        if workflow_result.get('pdf_path'):
            lines.append(f"<qqfile>{workflow_result['pdf_path']}</qqfile>")
        
        # 添加XLSX文件
        if workflow_result.get('xlsx_path'):
            lines.append(f"<qqfile>{workflow_result['xlsx_path']}</qqfile>")
        
        lines.append("")
        lines.append("💡 需要发送到邮箱？回复：发送到 xxx@example.com")
        lines.append("")
        lines.append("🦫 海狸 | 靠得住、能干事、在状态")
        
        return "\n".join(lines)


# 测试
if __name__ == "__main__":
    workflow = QuoteWorkflow()
    
    test_quote = {
        'order_id': 'ORD-20260402-TEST',
        'part_name': '测试零件',
        'material': '304不锈钢',
        'quantity': 1,
        'tolerance': '±0.05mm',
        'surface': '本色',
        'ra': 3.2,
        'volume_cm3': 10.69,
        'area_cm2': 310.28,
        'dimensions': (150.0, 150.0, 6.3),
        'material_cost': 4.88,
        'machining_cost': 234.29,
        'surface_cost': 0.00,
        'total_price': 239.17,
        'lead_time_days': 3,
        'ai_analysis': [
            "📦 中型零件，建议使用标准型材切割下料",
            "⚙️ 推荐工艺：CNC加工 → 3轴加工中心",
        ]
    }
    
    result = workflow.process_quote(test_quote)
    print("工作流结果:", result)
    
    qq_msg = workflow.get_qq_message(test_quote, result)
    print("\nQQ消息:")
    print(qq_msg)