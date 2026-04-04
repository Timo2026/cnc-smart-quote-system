#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单PDF生成器 - 标准模板版 v3.1
修复空白框问题：空字段显示"-"或自动隐藏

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

# 字体配置
def register_fonts():
    fonts = {}
    for path in ['/usr/share/fonts/wqy-microhei/wqy-microhei.ttc']:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('Chinese', path))
                fonts['chinese'] = 'Chinese'
                break
            except: pass
    for path in ['/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf']:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('English', path))
                fonts['english'] = 'English'
                break
            except: pass
    for path in ['/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf']:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('Bold', path))
                fonts['bold'] = 'Bold'
                break
            except: pass
    return fonts

FONT = register_fonts()
CHINESE = FONT.get('chinese', 'Helvetica')
ENGLISH = FONT.get('english', 'Helvetica')
BOLD = FONT.get('bold', 'Helvetica-Bold')

# 颜色
BLUE = colors.HexColor('#0066CC')
LIGHT_BLUE = colors.HexColor('#E6F3FF')
GRAY = colors.HexColor('#F5F5F5')
GREEN = colors.HexColor('#28A745')


class StandardQuotePDFGenerator:
    """标准报价单PDF生成器 v3.1 - 修复空白框"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_styles()
    
    def _setup_styles(self):
        self.styles.add(ParagraphStyle(
            name='QuoteTitle', fontName=BOLD, fontSize=20,
            textColor=BLUE, alignment=1, spaceAfter=10
        ))
        self.styles.add(ParagraphStyle(
            name='SectionTitle', fontName=BOLD, fontSize=12,
            textColor=BLUE, spaceBefore=10, spaceAfter=5
        ))
        self.styles.add(ParagraphStyle(
            name='QuoteBody', fontName=CHINESE, fontSize=9, leading=12
        ))
        self.styles.add(ParagraphStyle(
            name='QuoteNote', fontName=CHINESE, fontSize=8,
            textColor=colors.HexColor('#333333'), leading=10
        ))
    
    def _safe_value(self, value, placeholder='-'):
        """处理空值，返回占位符"""
        if value is None or str(value).strip() == '':
            return placeholder
        return str(value)
    
    def _build_info_rows(self, data_dict):
        """构建信息行，跳过完全为空的行"""
        rows = []
        for label, value in data_dict:
            safe_val = self._safe_value(value)
            rows.append([label, safe_val])
        return rows
    
    def generate(self, quote: dict, output: str) -> str:
        """生成报价单PDF"""
        doc = SimpleDocTemplate(
            output, pagesize=A4,
            leftMargin=1.5*cm, rightMargin=1.5*cm,
            topMargin=1.5*cm, bottomMargin=1.5*cm
        )
        
        elements = []
        
        # ========== 标题 ==========
        title = Paragraph(
            f"报价 {quote.get('order_id', 'N/A')}",
            self.styles['QuoteTitle']
        )
        elements.append(title)
        elements.append(Spacer(1, 0.3*cm))
        
        # ========== 客户信息（只显示有值的字段） ==========
        elements.append(Paragraph("客户信息", self.styles['SectionTitle']))
        
        # 构建客户信息，空值显示"-"
        customer_fields = [
            ('客户', quote.get('customer_name')),
            ('联系人', quote.get('contact')),
            ('联系电话', quote.get('phone')),
            ('收货地址', quote.get('shipping_address')),
        ]
        
        customer_info = self._build_info_rows(customer_fields)
        
        customer_table = Table(customer_info, colWidths=[2.5*cm, 7*cm])
        customer_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (0, -1), GRAY),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#666666') if not any([quote.get('customer_name'), quote.get('contact'), quote.get('phone'), quote.get('shipping_address')]) else colors.black),
        ]))
        elements.append(customer_table)
        elements.append(Spacer(1, 0.3*cm))
        
        # ========== 报价信息 ==========
        elements.append(Paragraph("报价信息", self.styles['SectionTitle']))
        
        quote_info = [
            ['报价编号', self._safe_value(quote.get('order_id'))],
            ['报价日期', datetime.now().strftime('%Y-%m-%d')],
            ['预计发货日期', self._safe_value(quote.get('shipping_date'), '待确认')],
        ]
        
        quote_table = Table(quote_info, colWidths=[2.5*cm, 5*cm])
        quote_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (0, -1), GRAY),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(quote_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # ========== 产品明细表 ==========
        elements.append(Paragraph("产品明细", self.styles['SectionTitle']))
        
        # 计算价格
        unit_price = quote.get('unit_price', 0)
        quantity = quote.get('quantity', 1)
        vat_rate = 0.13
        unit_price_vat = unit_price * (1 + vat_rate)
        total_price = unit_price_vat * quantity
        
        product_header = ['项目', '零件号码', '数量', '单价', 'VAT', '单价(含税)', '总价(含税)']
        product_row = [
            '1',
            self._safe_value(quote.get('part_name')),
            str(quantity),
            f"¥{unit_price:.2f}",
            '13.0%',
            f"¥{unit_price_vat:.2f}",
            f"¥{total_price:.2f}",
        ]
        
        product_table = Table([product_header, product_row], 
                             colWidths=[1*cm, 4*cm, 1.5*cm, 2*cm, 1.5*cm, 2.5*cm, 2.5*cm])
        product_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (-1, 0), BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('ALIGN', (3, 1), (-1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('FONTNAME', (0, 0), (-1, 0), BOLD),
        ]))
        elements.append(product_table)
        elements.append(Spacer(1, 0.3*cm))
        
        # ========== 零件详情 ==========
        elements.append(Paragraph("零件详情", self.styles['SectionTitle']))
        
        dims = quote.get('dimensions', (0, 0, 0))
        part_details = [
            ('零件名称', self._safe_value(quote.get('part_name'))),
            ('边框', f"{dims[0]}mm × {dims[1]}mm × {dims[2]}mm" if dims != (0,0,0) else '-'),
            ('工艺', 'CNC加工'),
            ('材料', self._safe_value(quote.get('material'))),
            ('后处理', self._safe_value(quote.get('surface'), '本色')),
            ('公差', self._safe_value(quote.get('tolerance'), 'ISO 2768 - 中等')),
            ('表面粗糙度', f"Ra {quote.get('ra', 3.2)}μm"),
            ('备注', self._safe_value(quote.get('notes'))),
        ]
        
        details_table = Table(part_details, colWidths=[3*cm, 15*cm])
        details_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (0, -1), LIGHT_BLUE),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(details_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # ========== 报价汇总 ==========
        elements.append(Paragraph("报价汇总", self.styles['SectionTitle']))
        
        total_vat = total_price - (unit_price * quantity)
        
        summary_data = [
            ('Parts', f"1 Parts, {quantity} Pieces"),
            ('VAT', f"¥{total_vat:.2f}"),
            ('订单总净额', f"¥{unit_price * quantity:.2f}"),
            ('订单总额（含VAT）', f"¥{total_price:.2f}"),
        ]
        
        summary_table = Table(summary_data, colWidths=[4*cm, 6*cm])
        summary_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, -1), (-1, -1), GREEN),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
            ('FONTNAME', (0, -1), (-1, -1), BOLD),
            ('FONTSIZE', (0, -1), (-1, -1), 12),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # ========== 注意事项 ==========
        elements.append(Paragraph("注意事项", self.styles['SectionTitle']))
        
        notes = [
            "- 此报价自生成之日起30天内有效",
            "- 我们已根据您提供的3D模型几何信息给出估价和交付时间",
            "- 由易生锈材料制成的零件可能会涂防锈剂",
        ]
        
        for note in notes:
            elements.append(Paragraph(note, self.styles['QuoteNote']))
        
        # ========== 页脚 ==========
        elements.append(Spacer(1, 1*cm))
        footer = Paragraph(
            f"CNC智能报价系统 v3.1 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            self.styles['QuoteNote']
        )
        elements.append(footer)
        
        doc.build(elements)
        return output


if __name__ == "__main__":
    gen = StandardQuotePDFGenerator()
    
    # 测试数据（包含部分空值）
    test = {
        'order_id': 'E-C1168464-TEST',
        'part_name': '20200000363盖板.STEP',
        'material': '铝合金-6061',
        'quantity': 3,
        'unit_price': 115.03,
        'surface': '阳极氧化(黑色)',
        'tolerance': 'ISO 2768 - 中等',
        'ra': 3.2,
        'dimensions': (27.0, 27.0, 4.0),
        # 以下为空值测试
        'customer_name': '',  # 空
        'contact': '',        # 空
        'phone': '',          # 空
        'shipping_address': '',  # 空
    }
    
    output = '/home/admin/.openclaw/workspace/cnc_quote_system/output/pdf/test_no_blank.pdf'
    gen.generate(test, output)
    print(f"✅ 已生成（空值显示为-）: {output}")