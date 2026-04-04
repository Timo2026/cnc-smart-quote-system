#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单PDF生成器 - 极简版 v4.0
简化布局，避免乱码，稳定可靠

作者: 海狸 🦫
"""

import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# 注册字体
def register_fonts():
    fonts = {}
    chinese_path = '/usr/share/fonts/wqy-microhei/wqy-microhei.ttc'
    if os.path.exists(chinese_path):
        try:
            pdfmetrics.registerFont(TTFont('CN', chinese_path))
            fonts['cn'] = 'CN'
        except: pass
    
    english_path = '/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf'
    if os.path.exists(english_path):
        try:
            pdfmetrics.registerFont(TTFont('EN', english_path))
            fonts['en'] = 'EN'
        except: pass
    
    bold_path = '/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf'
    if os.path.exists(bold_path):
        try:
            pdfmetrics.registerFont(TTFont('BOLD', bold_path))
            fonts['bold'] = 'BOLD'
        except: pass
    
    return fonts

FONTS = register_fonts()
CN = FONTS.get('cn', 'Helvetica')
EN = FONTS.get('en', 'Helvetica')
BOLD = FONTS.get('bold', 'Helvetica-Bold')


class SimpleQuotePDFGenerator:
    """极简版报价单PDF生成器"""
    
    def __init__(self):
        self.width, self.height = A4
    
    def generate(self, quote: dict, output: str) -> str:
        """生成极简PDF报价单"""
        doc = SimpleDocTemplate(
            output,
            pagesize=A4,
            leftMargin=2*cm,
            rightMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        elements = []
        
        # 使用getSampleStyleSheet避免样式冲突
        styles = getSampleStyleSheet()
        
        # ===== 标题 =====
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            fontName=BOLD,
            fontSize=16,
            textColor=colors.HexColor('#0066CC'),
            alignment=1,
            spaceAfter=20
        )
        elements.append(Paragraph("CNC智能报价单", title_style))
        
        # ===== 基本信息 =====
        elements.append(self._create_section("基本信息"))
        
        basic_data = [
            ["订单号", quote.get("order_id", "-")],
            ["零件名称", quote.get("part_name", "-")],
            ["材料", quote.get("material", "-")],
            ["数量", f"{quote.get('quantity', 1)} 件"],
            ["精度", quote.get("tolerance", "-")],
            ["表面处理", quote.get("surface", "本色")],
        ]
        
        basic_table = self._create_table(basic_data, [3*cm, 10*cm])
        elements.append(basic_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # ===== 尺寸信息 =====
        dims = quote.get("dimensions", (0, 0, 0))
        if dims != (0, 0, 0):
            elements.append(self._create_section("尺寸信息"))
            
            dim_data = [
                ["长", f"{dims[0]} mm"],
                ["宽", f"{dims[1]} mm"],
                ["高", f"{dims[2]} mm"],
            ]
            
            dim_table = self._create_table(dim_data, [3*cm, 10*cm])
            elements.append(dim_table)
            elements.append(Spacer(1, 0.5*cm))
        
        # ===== 价格信息 =====
        elements.append(self._create_section("价格信息"))
        
        unit_price = quote.get("unit_price", 0)
        quantity = quote.get("quantity", 1)
        vat_rate = 0.13
        unit_price_vat = unit_price * (1 + vat_rate)
        total_price = unit_price_vat * quantity
        total_vat = total_price - (unit_price * quantity)
        
        price_data = [
            ["单价(不含税)", f"¥ {unit_price:.2f}"],
            ["VAT (13%)", f"¥ {total_vat:.2f}"],
            ["单价(含税)", f"¥ {unit_price_vat:.2f}"],
            ["数量", f"{quantity} 件"],
            ["总价(含税)", f"¥ {total_price:.2f}"],
        ]
        
        price_table = self._create_table(price_data, [4*cm, 5*cm])
        price_table.setStyle(TableStyle([
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#28A745')),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
            ('FONTNAME', (0, -1), (-1, -1), BOLD),
            ('FONTSIZE', (0, -1), (-1, -1), 12),
        ]))
        elements.append(price_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # ===== 交期 =====
        elements.append(self._create_section("交期"))
        lead_time = quote.get("lead_time_days", 3)
        elements.append(Paragraph(f"预计交货期: {lead_time} 个工作日", styles['Normal']))
        elements.append(Spacer(1, 0.5*cm))
        
        # ===== 备注 =====
        if quote.get("notes"):
            elements.append(self._create_section("备注"))
            elements.append(Paragraph(quote.get("notes", ""), styles['Normal']))
            elements.append(Spacer(1, 0.5*cm))
        
        # ===== 页脚 =====
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=8,
            textColor=colors.grey
        )
        elements.append(Spacer(1, 1*cm))
        elements.append(Paragraph(
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | 报价有效期: 30天",
            footer_style
        ))
        
        # 生成PDF
        doc.build(elements)
        return output
    
    def _create_section(self, title: str) -> Paragraph:
        """创建小节标题"""
        styles = getSampleStyleSheet()
        style = ParagraphStyle(
            'Section',
            parent=styles['Normal'],
            fontName=BOLD,
            fontSize=12,
            textColor=colors.HexColor('#0066CC'),
            spaceBefore=10,
            spaceAfter=5
        )
        return Paragraph(title, style)
    
    def _create_table(self, data: list, col_widths: list) -> Table:
        """创建简单表格"""
        table = Table(data, colWidths=col_widths)
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CN),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E6F3FF')),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ]))
        return table


# 测试
if __name__ == "__main__":
    gen = SimpleQuotePDFGenerator()
    
    test = {
        'order_id': 'E-C1168464-TEST',
        'part_name': 'X90防水试验工装',
        'material': '304不锈钢',
        'quantity': 20,
        'unit_price': 261.25,
        'surface': '本色',
        'tolerance': '±0.1mm',
        'dimensions': (150.0, 150.0, 6.3),
    }
    
    output = '/home/admin/.openclaw/workspace/cnc_quote_system/output/pdf/simple_quote.pdf'
    gen.generate(test, output)
    print(f"✅ 极简PDF已生成: {output}")