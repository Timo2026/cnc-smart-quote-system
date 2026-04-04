#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一PDF生成器模块
解决重复模块和中文乱码问题

作者: 海狸 🦫 (OpenClaw AI Agent)
日期: 2026-04-01
"""

import os
from datetime import datetime
from typing import Dict, Optional, List

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


class ChineseFontManager:
    """中文字体管理器"""
    
    def __init__(self):
        self.font_registered = False
        self.font_name = 'Helvetica'  # 默认字体
        self.font_path = None
        
    def detect_and_register_fonts(self) -> bool:
        """检测并注册可用的中文字体"""
        if self.font_registered:
            return True
            
        # 常见的中文字体路径
        font_paths = [
            # 文泉驿字体
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            '/usr/share/fonts/wqy-microhei/wqy-microhei.ttc',
            # Noto字体
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
            # 思源黑体
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
            # Windows字体路径
            'C:/Windows/Fonts/msyh.ttc',  # 微软雅黑
            'C:/Windows/Fonts/simhei.ttf',  # SimHei
            # macOS字体路径
            '/System/Library/Fonts/Helvetica.ttc',
            '/System/Library/Fonts/PingFang.ttc',
            # 通用路径
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        ]
        
        # 检查环境变量指定的字体
        env_font_path = os.environ.get('CHINESE_FONT_PATH')
        if env_font_path and os.path.exists(env_font_path):
            font_paths.insert(0, env_font_path)
        
        for font_path in font_paths:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    self.font_name = 'ChineseFont'
                    self.font_path = font_path
                    self.font_registered = True
                    print(f"✅ 成功注册中文字体: {font_path}")
                    return True
                except Exception as e:
                    print(f"❌ 字体注册失败 {font_path}: {e}")
                    continue
        
        print("⚠️ 未找到可用的中文字体，使用默认字体")
        return False
    
    def get_font_name(self) -> str:
        """获取当前使用的字体名"""
        if not self.font_registered:
            self.detect_and_register_fonts()
        return self.font_name


class UnifiedPDFGenerator:
    """统一的PDF生成器"""
    
    def __init__(self):
        self.font_manager = ChineseFontManager()
    
    def validate_output_path(self, output_path: str) -> str:
        """验证并清理输出路径，防止路径遍历攻击"""
        # 规范化路径
        normalized_path = os.path.normpath(output_path)
        
        # 获取允许的目录（用户工作空间）
        allowed_base = os.path.expanduser("~/.openclaw/workspace/")
        
        # 确保输出路径在允许的目录内
        if not normalized_path.startswith(allowed_base):
            raise ValueError(f"输出路径不在允许的目录内: {normalized_path}")
        
        # 创建目录
        output_dir = os.path.dirname(normalized_path)
        os.makedirs(output_dir, exist_ok=True)
        
        return normalized_path
    
    def generate_basic_quote_pdf(self, quote_data: Dict, output_path: str) -> Optional[str]:
        """
        生成基础报价单PDF（解决重复功能问题）
        
        Args:
            quote_data: 报价数据字典
            output_path: 输出路径
            
        Returns:
            PDF文件路径
        """
        if not HAS_REPORTLAB:
            print("❌ reportlab未安装，无法生成PDF")
            return None
        
        # 验证输出路径
        safe_output_path = self.validate_output_path(output_path)
        
        # 注册字体
        if not self.font_manager.detect_and_register_fonts():
            print("⚠️ 无法注册中文字体，PDF中文字体可能显示异常")
        
        doc = SimpleDocTemplate(
            safe_output_path,
            pagesize=A4,
            rightMargin=20*mm,
            leftMargin=20*mm,
            topMargin=20*mm,
            bottomMargin=20*mm
        )
        
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=1,  # 居中
            spaceAfter=20,
            fontName=self.font_manager.get_font_name()
        )
        
        elements = []
        
        # 标题
        elements.append(Paragraph("CNC零件报价单", title_style))
        elements.append(Spacer(1, 10*mm))
        
        # 基本信息
        info_data = [
            ["报价编号", quote_data.get("quote_id", f"QT-{datetime.now().strftime('%Y%m%d_%H%M%S')}")],
            ["报价日期", datetime.now().strftime("%Y-%m-%d")],
            ["有效期", "7天"],
            ["零件名称", quote_data.get("part_name", "-")],
            ["零件编号", quote_data.get("part_number", "-")],
            ["材料", quote_data.get("material", "-")],
            ["数量", f"{quote_data.get('quantity', 0)} 件"],
        ]
        
        info_table = Table(info_data, colWidths=[60*mm, 100*mm])
        info_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(info_table)
        elements.append(Spacer(1, 10*mm))
        
        # 尺寸信息
        elements.append(Paragraph("§ 几何参数", styles['Heading2']))
        dim_data = [
            ["参数", "数值"],
            ["长度", f"{quote_data.get('length', 0):.2f} mm"],
            ["宽度", f"{quote_data.get('width', 0):.2f} mm"],
            ["高度", f"{quote_data.get('height', 0):.2f} mm"],
            ["体积", f"{quote_data.get('volume', 0):.2f} cm³"],
            ["重量", f"{quote_data.get('weight', 0):.2f} g"],
        ]
        
        dim_table = Table(dim_data, colWidths=[60*mm, 100*mm])
        dim_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(dim_table)
        elements.append(Spacer(1, 10*mm))
        
        # 费用明细
        elements.append(Paragraph("§ 费用明细", styles['Heading2']))
        total_cost = quote_data.get('total_cost', 1)
        cost_data = [
            ["项目", "金额 (元)", "占比"],
            ["材料费", f"{quote_data.get('material_cost', 0):.2f}", f"{quote_data.get('material_cost', 0)/total_cost*100:.1f}%"],
            ["加工费", f"{quote_data.get('machining_cost', 0):.2f}", f"{quote_data.get('machining_cost', 0)/total_cost*100:.1f}%"],
            ["表面处理费", f"{quote_data.get('surface_cost', 0):.2f}", f"{quote_data.get('surface_cost', 0)/total_cost*100:.1f}%"],
            ["小计", f"{quote_data.get('subtotal', 0):.2f}", "100%"],
        ]
        
        if quote_data.get('discount', 1.0) < 1.0:
            discount_amt = quote_data.get('subtotal', 0) * (1 - quote_data.get('discount', 1.0))
            cost_data.append(["批量折扣", f"-{discount_amt:.2f}", f"{(1-quote_data.get('discount', 1.0))*100:.0f}%"])
        
        cost_data.append(["总计", f"{quote_data.get('total_cost', 0):.2f}", "-"])
        
        cost_table = Table(cost_data, colWidths=[50*mm, 50*mm, 50*mm])
        cost_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, -1), (-1, -1), colors.lightgrey),
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('FONTNAME', (0, -1), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, -1), (-1, -1), 11),
        ]))
        elements.append(cost_table)
        elements.append(Spacer(1, 10*mm))
        
        # 技术要求
        tech_reqs = quote_data.get('tech_requirements', [])
        if tech_reqs:
            elements.append(Paragraph("§ 技术要求", styles['Heading2']))
            for req in tech_reqs:
                elements.append(Paragraph(f"• {req}", styles['Normal']))
        
        # 备注
        elements.append(Spacer(1, 10*mm))
        elements.append(Paragraph("§ 备注", styles['Heading2']))
        elements.append(Paragraph("1. 此报价为含税价格", styles['Normal']))
        elements.append(Paragraph("2. 有效期7天", styles['Normal']))
        elements.append(Paragraph("3. 具体交期以确认为准", styles['Normal']))
        
        # 签名
        elements.append(Spacer(1, 20*mm))
        elements.append(Paragraph("🦫 海狸 | 靠得住、能干事、在状态", styles['Normal']))
        elements.append(Paragraph("[☁️云端] OpenClaw 智能报价系统", styles['Normal']))
        
        try:
            doc.build(elements)
            print(f"✅ PDF生成完成: {safe_output_path}")
            return safe_output_path
        except Exception as e:
            print(f"❌ PDF生成失败: {e}")
            return None


# 全局实例
pdf_generator = UnifiedPDFGenerator()


def generate_quote_pdf(quote_data: Dict, output_path: str) -> Optional[str]:
    """
    生成报价单PDF的便捷函数
    
    Args:
        quote_data: 报价数据字典
        output_path: 输出路径
        
    Returns:
        PDF文件路径
    """
    return pdf_generator.generate_basic_quote_pdf(quote_data, output_path)


# 测试函数
def test_pdf_generation():
    """测试PDF生成功能"""
    test_data = {
        "quote_id": "QT-20260401-TEST",
        "part_name": "测试零件",
        "part_number": "H10002A05",
        "material": "T2紫铜",
        "quantity": 60,
        "length": 53.91,
        "width": 33.98,
        "height": 34.86,
        "volume": 63.85,
        "weight": 852.4,
        "material_cost": 3170.92,
        "machining_cost": 2400.00,
        "surface_cost": 411.24,
        "subtotal": 5982.16,
        "discount": 0.95,
        "total_cost": 5683.05,
        "tech_requirements": [
            "镀银 Ep·Ag1",
            "铜打底 1μm",
            "镍打底 3-5μm",
            "公差 ±0.1mm"
        ]
    }
    
    output_dir = os.path.expanduser("~/.openclaw/workspace/test_quotes/")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_quote.pdf")
    
    result = generate_quote_pdf(test_data, output_path)
    if result:
        print(f"✅ 测试PDF生成成功: {result}")
        return result
    else:
        print("❌ 测试PDF生成失败")
        return None


if __name__ == "__main__":
    test_pdf_generation()