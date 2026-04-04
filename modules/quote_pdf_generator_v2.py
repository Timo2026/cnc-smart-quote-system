#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单PDF生成器（彻底修复版）
- 价格计算修正：显示折扣后单价
- 字体彻底修复：多语言支持

作者: 海狸 🦫
版本: v2.2-final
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

# ============================
# 字体配置（多语言支持）
# ============================

def register_fonts():
    """注册所有可用字体"""
    fonts = {}
    
    # 中文字体（优先）
    chinese_paths = [
        '/usr/share/fonts/wqy-microhei/wqy-microhei.ttc',
        '/home/admin/.openclaw/workspace/fonts/wqy-microhei.ttc',
    ]
    for path in chinese_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('Chinese', path))
                fonts['chinese'] = 'Chinese'
                break
            except: pass
    
    # 英文字体
    english_paths = [
        '/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf',
        '/home/admin/.openclaw/workspace/fonts/LiberationSans-Regular.ttf',
    ]
    for path in english_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('English', path))
                fonts['english'] = 'English'
                break
            except: pass
    
    # 粗体
    bold_paths = [
        '/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf',
        '/home/admin/.openclaw/workspace/fonts/LiberationSans-Bold.ttf',
    ]
    for path in bold_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('Bold', path))
                fonts['bold'] = 'Bold'
                break
            except: pass
    
    return fonts

FONT = register_fonts()
CHINESE_FONT = FONT.get('chinese', 'Helvetica')
ENGLISH_FONT = FONT.get('english', 'Helvetica')
BOLD_FONT = FONT.get('bold', 'Helvetica-Bold')


class QuotePDFGenerator:
    """报价单PDF生成器（彻底修复版）"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_styles()
    
    def _setup_styles(self):
        """设置样式"""
        self.styles.add(ParagraphStyle(
            name='Title', fontName=BOLD_FONT, fontSize=18, alignment=1, spaceAfter=20
        ))
        self.styles.add(ParagraphStyle(
            name='Normal', fontName=CHINESE_FONT, fontSize=10, leading=14
        ))
        self.styles.add(ParagraphStyle(
            name='Bold', fontName=BOLD_FONT, fontSize=12, leading=16
        ))
    
    def generate(self, quote: dict, output: str) -> str:
        """生成PDF报价单"""
        doc = SimpleDocTemplate(output, pagesize=A4, 
                               leftMargin=2*cm, rightMargin=2*cm,
                               topMargin=2*cm, bottomMargin=2*cm)
        elements = []
        
        # 标题
        elements.append(Paragraph("CNC智能报价单", self.styles['Title']))
        elements.append(Spacer(1, 0.5*cm))
        
        # 基本信息
        info = [
            ['订单号', quote.get('order_id')],
            ['零件', quote.get('part_name')],
            ['材料', quote.get('material')],
            ['数量', f"{quote.get('quantity')}件"],
            ['精度', quote.get('tolerance')],
            ['表面', quote.get('surface')],
            ['Ra', f"Ra {quote.get('ra')}"],
        ]
        t = Table(info, colWidths=[4*cm, 10*cm])
        t.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), CHINESE_FONT),
            ('FONTSIZE', (0,0), (-1,-1), 10),
            ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 0.5*cm))
        
        # 费用明细（修正版）
        elements.append(Paragraph("费用明细", self.styles['Normal']))
        
        # 计算正确单价
        total = quote.get('total_price', 0)
        qty = quote.get('quantity', 1)
        unit_price = total / qty if qty > 0 else total
        
        cost = [
            ['项目', '金额'],
            ['材料费', f"¥{quote.get('material_cost', 0):.2f}"],
            ['加工费', f"¥{quote.get('machining_cost', 0):.2f}"],
            ['表面处理', f"¥{quote.get('surface_cost', 0):.2f}"],
            ['总计', f"¥{total:.2f}"],
            ['单价(折扣后)', f"¥{unit_price:.2f}/件"],  # ✅ 修正
        ]
        
        if quote.get('batch_discount'):
            cost.append(['批量折扣', quote.get('batch_discount')])
        
        ct = Table(cost, colWidths=[8*cm, 6*cm])
        ct.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), CHINESE_FONT),
            ('FONTSIZE', (0,0), (-1,0), 10),
            ('BACKGROUND', (0,0), (-1,0), colors.darkblue),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('BACKGROUND', (0,-2), (-1,-1), colors.lightgreen),
            ('FONTNAME', (0,-2), (-1,-1), BOLD_FONT),
            ('FONTSIZE', (0,-2), (-1,-1), 12),
            ('ALIGN', (1,0), (1,-1), 'RIGHT'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(ct)
        elements.append(Spacer(1, 0.5*cm))
        
        # 交期
        lead = quote.get('lead_time_days', 3)
        elements.append(Paragraph(f"交期: {lead}个工作日", self.styles['Normal']))
        
        # AI分析（移除emoji）
        if quote.get('ai_analysis'):
            elements.append(Spacer(1, 0.3*cm))
            elements.append(Paragraph("AI工艺分析", self.styles['Normal']))
            for a in quote['ai_analysis'][:5]:
                elements.append(Paragraph(a, self.styles['Normal']))
        
        # 页脚
        elements.append(Spacer(1, 1*cm))
        elements.append(Paragraph(
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | v2.2",
            self.styles['Normal']
        ))
        
        doc.build(elements)
        return output


if __name__ == "__main__":
    gen = QuotePDFGenerator()
    test = {
        'order_id': 'TEST',
        'part_name': '测试零件',
        'material': '304不锈钢',
        'quantity': 20,
        'total_price': 5225.02,
        'unit_price': 261.25,
        'batch_discount': '15%',
    }
    gen.generate(test, '/tmp/test.pdf')
    print("✅ 测试成功")