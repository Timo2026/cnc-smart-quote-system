#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单PDF生成器（字体修复版）
生成标准格式的报价单PDF文档

作者: 海狸 🦫
版本: v2.1-fixed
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

# 字体目录
FONT_DIR = "/home/admin/.openclaw/workspace/fonts"

# 注册字体
def register_fonts():
    """注册所有可用字体"""
    fonts_registered = {}
    
    # 1. 中文字体
    chinese_fonts = [
        ('WQY', f"{FONT_DIR}/wqy-microhei.ttc"),
        ('WQY_SYSTEM', "/usr/share/fonts/wqy-microhei/wqy-microhei.ttc"),
    ]
    for name, path in chinese_fonts:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                fonts_registered['chinese'] = name
                print(f"✅ 中文字体已注册: {name}")
                break
            except Exception as e:
                print(f"⚠️ 中文字体注册失败: {e}")
    
    # 2. 英文字体
    english_fonts = [
        ('Liberation', f"{FONT_DIR}/LiberationSans-Regular.ttf"),
        ('LiberationBold', f"{FONT_DIR}/LiberationSans-Bold.ttf"),
        ('LiberationMono', f"{FONT_DIR}/LiberationMono-Regular.ttf"),
        ('LiberationSerif', f"{FONT_DIR}/LiberationSerif-Regular.ttf"),
    ]
    for name, path in english_fonts:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                fonts_registered[name] = name
                print(f"✅ 英文字体已注册: {name}")
            except Exception as e:
                print(f"⚠️ 英文字体注册失败: {e}")
    
    # 3. 系统字体备用
    system_fonts = [
        ('LiberationSans', "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf"),
        ('LiberationSansBold', "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf"),
    ]
    for name, path in system_fonts:
        if os.path.exists(path) and name not in fonts_registered:
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                fonts_registered[name] = name
                print(f"✅ 系统字体已注册: {name}")
            except Exception as e:
                print(f"⚠️ 系统字体注册失败: {e}")
    
    return fonts_registered

# 注册字体
FONT_CONFIG = register_fonts()

# 主字体选择
CHINESE_FONT = FONT_CONFIG.get('chinese', 'Helvetica')
ENGLISH_FONT = FONT_CONFIG.get('Liberation', 'Helvetica')
BOLD_FONT = FONT_CONFIG.get('LiberationBold', 'Helvetica-Bold')
MONO_FONT = FONT_CONFIG.get('LiberationMono', 'Courier')


class QuotePDFGenerator:
    """报价单PDF生成器"""
    
    def __init__(self):
        self.width, self.height = A4
        self.styles = getSampleStyleSheet()
        self._setup_styles()
    
    def _setup_styles(self):
        """设置样式"""
        # 标题样式
        self.styles.add(ParagraphStyle(
            name='ChineseTitle',
            fontName=CHINESE_FONT,
            fontSize=18,
            alignment=1,  # 居中
            spaceAfter=20
        ))
        
        # 正文样式
        self.styles.add(ParagraphStyle(
            name='ChineseNormal',
            fontName=CHINESE_FONT,
            fontSize=10,
            leading=14
        ))
        
        # 粗体样式
        self.styles.add(ParagraphStyle(
            name='ChineseBold',
            fontName=BOLD_FONT,
            fontSize=12,
            leading=16
        ))
        
        # 价格样式
        self.styles.add(ParagraphStyle(
            name='PriceStyle',
            fontName=BOLD_FONT,
            fontSize=14,
            textColor=colors.darkgreen,
            alignment=2,  # 右对齐
        ))
    
    def generate(self, quote_result: dict, output_path: str) -> str:
        """
        生成PDF报价单
        
        Args:
            quote_result: 报价结果字典
            output_path: 输出文件路径
            
        Returns:
            生成的PDF文件路径
        """
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            leftMargin=2*cm,
            rightMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        elements = []
        
        # 1. 标题
        title = Paragraph("CNC智能报价单", self.styles['ChineseTitle'])
        elements.append(title)
        elements.append(Spacer(1, 0.5*cm))
        
        # 2. 基本信息
        basic_data = [
            ['订单号', quote_result.get('order_id', 'N/A')],
            ['零件名称', quote_result.get('part_name', 'N/A')],
            ['材料', quote_result.get('material', 'N/A')],
            ['数量', f"{quote_result.get('quantity', 1)}件"],
            ['精度', quote_result.get('tolerance', 'N/A')],
            ['表面处理', quote_result.get('surface', '本色')],
            ['Ra', f"Ra {quote_result.get('ra', 3.2)}"],
        ]
        
        basic_table = Table(basic_data, colWidths=[4*cm, 10*cm])
        basic_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(basic_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # 3. 尺寸参数
        if quote_result.get('volume_cm3') or quote_result.get('area_cm2'):
            dim_title = Paragraph("尺寸参数", self.styles['ChineseNormal'])
            elements.append(dim_title)
            
            dim_data = [
                ['体积', f"{quote_result.get('volume_cm3', 0):.4f} cm3"],
                ['表面积', f"{quote_result.get('area_cm2', 0):.2f} cm2"],
            ]
            
            if quote_result.get('dimensions'):
                dims = quote_result['dimensions']
                dim_data.append(['尺寸', f"{dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} mm"])
            
            dim_table = Table(dim_data, colWidths=[4*cm, 10*cm])
            dim_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BACKGROUND', (0, 0), (0, -1), colors.lavender),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
            ]))
            elements.append(dim_table)
            elements.append(Spacer(1, 0.5*cm))
        
        # 4. 费用明细
        cost_title = Paragraph("费用明细", self.styles['ChineseNormal'])
        elements.append(cost_title)
        
        total_price = quote_result.get('total_price', 0)
        quantity = quote_result.get('quantity', 1)
        unit_price = total_price / quantity if quantity > 0 else total_price
        
        cost_data = [
            ['项目', '金额(元)'],
            ['材料费', f"{quote_result.get('material_cost', 0):.2f}"],
            ['加工费', f"{quote_result.get('machining_cost', 0):.2f}"],
            ['表面处理', f"{quote_result.get('surface_cost', 0):.2f}"],
            ['总计', f"{total_price:.2f}"],
            ['单价', f"{unit_price:.2f}/件"],
        ]
        
        cost_table = Table(cost_data, colWidths=[8*cm, 6*cm])
        cost_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('BACKGROUND', (0, -2), (-1, -1), colors.lightgreen),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('FONTNAME', (0, -2), (-1, -1), BOLD_FONT),
            ('FONTSIZE', (0, -2), (-1, -1), 12),
        ]))
        elements.append(cost_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # 5. 交期
        lead_time = quote_result.get('lead_time_days', 3)
        lead_title = Paragraph(f"交期: {lead_time}个工作日", self.styles['ChineseNormal'])
        elements.append(lead_title)
        elements.append(Spacer(1, 0.5*cm))
        
        # 6. AI工艺分析
        if quote_result.get('ai_analysis'):
            ai_title = Paragraph("AI工艺分析", self.styles['ChineseNormal'])
            elements.append(ai_title)
            
            for analysis in quote_result['ai_analysis'][:5]:
                # 移除特殊符号，使用普通文本
                clean_analysis = analysis.replace('📦', '[材料]').replace('⚙️', '[工艺]').replace('🔧', '[流程]').replace('💰', '[价格]')
                p = Paragraph(clean_analysis, self.styles['ChineseNormal'])
                elements.append(p)
            
            elements.append(Spacer(1, 0.5*cm))
        
        # 7. 注意事项
        notes_title = Paragraph("注意事项", self.styles['ChineseNormal'])
        elements.append(notes_title)
        
        notes = [
            "本报价仅供参考，最终价格以实际生产为准",
            "报价有效期：7天",
            "如有疑问请联系客服",
        ]
        
        for note in notes:
            p = Paragraph(note, self.styles['ChineseNormal'])
            elements.append(p)
        
        # 8. 页脚
        elements.append(Spacer(1, 1*cm))
        footer = Paragraph(
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | CNC智能报价系统 v2.1",
            self.styles['ChineseNormal']
        )
        elements.append(footer)
        
        # 生成PDF
        doc.build(elements)
        
        return output_path


# 测试
if __name__ == "__main__":
    print("=== 测试PDF生成器（字体修复版） ===")
    
    generator = QuotePDFGenerator()
    
    test_quote = {
        'order_id': 'ORD-20260402-TEST',
        'part_name': '测试零件',
        'material': '304不锈钢',
        'quantity': 20,
        'tolerance': '±0.1mm',
        'surface': '本色',
        'ra': 3.2,
        'volume_cm3': 141.75,
        'area_cm2': 310.28,
        'dimensions': (150.0, 150.0, 6.3),
        'material_cost': 562.04,
        'machining_cost': 4747.28,
        'surface_cost': 0.00,
        'total_price': 5225.02,
        'unit_price': 307.35,
        'lead_time_days': 5,
        'ai_analysis': [
            '[材料] 中型零件，建议使用标准型材切割下料',
            '[工艺] 推荐工艺：CNC加工',
            '[价格] 批量20件，享受15%折扣',
        ]
    }
    
    output = "/home/admin/.openclaw/workspace/cnc_quote_system/output/pdf/test_fixed.pdf"
    generator.generate(test_quote, output)
    print(f"✅ PDF已生成: {output}")