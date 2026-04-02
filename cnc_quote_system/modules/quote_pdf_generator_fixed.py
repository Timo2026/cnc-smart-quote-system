#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单PDF生成器 - Xometry风格 (修复版)
解决中文乱码和异常处理问题
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white, black
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from datetime import datetime
import os

# ============== 字体配置 ==============
# 多种中文字体路径备用
CHINESE_FONT_PATHS = [
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',      # 文泉驿微米黑
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',       # 文泉驿正黑
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',    # DejaVu Sans
    '/System/Library/Fonts/PingFang.ttc',                 # macOS
    '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc', # Noto Sans
]

CHINESE_FONT_NAME = 'ChineseFont'
REGISTERED_FONT = False

def register_chinese_font():
    """注册中文字体 - 支持多种备选路径"""
    global REGISTERED_FONT
    
    if REGISTERED_FONT:
        return True
    
    for font_path in CHINESE_FONT_PATHS:
        if os.path.exists(font_path):
            try:
                pdfmetrics.registerFont(TTFont(CHINESE_FONT_NAME, font_path))
                print(f"✓ 成功注册字体: {font_path}")
                REGISTERED_FONT = True
                return True
            except Exception as e:
                print(f"✗ 字体注册失败 ({font_path}): {e}")
                continue
    
    # 如果所有备选字体都失败，使用基础字体
    print("⚠️ 所有中文字体均注册失败，使用默认字体，可能导致中文乱码")
    return False

def safe_str(value):
    """安全字符串转换，防止None值导致错误"""
    if value is None:
        return ""
    return str(value)

def validate_output_path(output_path):
    """验证输出路径安全性，防止路径遍历攻击"""
    # 规范化路径
    normalized_path = os.path.normpath(output_path)
    
    # 检查是否包含上级目录引用
    if '..' in normalized_path.split(os.sep):
        raise ValueError("输出路径不能包含上级目录引用 (..)")
    
    # 检查扩展名
    if not normalized_path.lower().endswith('.pdf'):
        raise ValueError("输出路径必须是PDF文件")
    
    # 确保目录存在
    output_dir = os.path.dirname(normalized_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    return normalized_path

# ============== Xometry风格颜色 ==============
XOMETRY_BLUE = HexColor('#0066FF')      # 主色
XOMETRY_DARK = HexColor('#1A1A2E')      # 深色文字
XOMETRY_GRAY = HexColor('#6B7280')      # 灰色文字
XOMETRY_LIGHT = HexColor('#F3F4F6')     # 浅灰背景
XOMETRY_GREEN = HexColor('#10B981')     # 成功色
XOMETRY_BORDER = HexColor('#E5E7EB')    # 边框色

# ============== 样式定义 ==============
def get_styles():
    """获取样式"""
    font_name = CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'
    
    return {
        'brand': ParagraphStyle(
            'Brand',
            fontName=font_name,
            fontSize=24,
            textColor=XOMETRY_BLUE,
            spaceAfter=0,
        ),
        'title': ParagraphStyle(
            'Title',
            fontName=font_name,
            fontSize=16,
            textColor=XOMETRY_DARK,
            spaceAfter=5,
            spaceBefore=10,
        ),
        'subtitle': ParagraphStyle(
            'Subtitle',
            fontName=font_name,
            fontSize=12,
            textColor=XOMETRY_GRAY,
            spaceAfter=10,
        ),
        'price': ParagraphStyle(
            'Price',
            fontName=font_name,
            fontSize=28,
            textColor=XOMETRY_BLUE,
            alignment=1,
        ),
        'price_label': ParagraphStyle(
            'PriceLabel',
            fontName=font_name,
            fontSize=10,
            textColor=XOMETRY_GRAY,
            alignment=1,
        ),
        'section': ParagraphStyle(
            'Section',
            fontName=font_name,
            fontSize=11,
            textColor=XOMETRY_DARK,
            spaceBefore=15,
            spaceAfter=8,
        ),
        'normal': ParagraphStyle(
            'Normal',
            fontName=font_name,
            fontSize=9,
            textColor=XOMETRY_DARK,
            leading=12,
        ),
        'small': ParagraphStyle(
            'Small',
            fontName=font_name,
            fontSize=8,
            textColor=XOMETRY_GRAY,
        ),
    }

# ============== 生成报价单 ==============
def generate_quote_pdf(quote_data: dict, output_path: str) -> str:
    """
    生成Xometry风格报价单PDF
    
    Args:
        quote_data: 报价数据字典
        output_path: 输出路径
    
    Returns:
        生成的PDF路径
    
    Raises:
        ValueError: 输入参数不合法
        Exception: 字体注册失败或其他错误
    """
    # 验证输入
    if not isinstance(quote_data, dict):
        raise ValueError("quote_data 必须是字典类型")
    
    if not output_path or not isinstance(output_path, str):
        raise ValueError("output_path 必须是非空字符串")
    
    # 验证并清理输出路径
    clean_output_path = validate_output_path(output_path)
    
    # 注册字体
    if not register_chinese_font():
        raise Exception("无法注册中文字体，可能导致中文显示异常")
    
    # 创建文档
    doc = SimpleDocTemplate(
        clean_output_path,
        pagesize=A4,
        leftMargin=15*mm,
        rightMargin=15*mm,
        topMargin=10*mm,
        bottomMargin=10*mm
    )
    
    # 获取样式
    styles = get_styles()
    
    # 构建内容
    elements = []
    
    # ========== 顶部品牌区 ==========
    brand_table = Table(
        [[Paragraph('靠谱CNC', styles['brand']), 
          Paragraph('智能报价系统', styles['subtitle'])]],
        colWidths=[100*mm, 75*mm]
    )
    brand_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(brand_table)
    
    # 分隔线
    elements.append(Spacer(1, 3*mm))
    line_table = Table([['']], colWidths=[175*mm], rowHeights=[1])
    line_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), XOMETRY_BORDER),
    ]))
    elements.append(line_table)
    elements.append(Spacer(1, 5*mm))
    
    # ========== 报价信息区 ==========
    info_data = [
        ['报价编号', safe_str(quote_data.get('quote_id', '')), '报价日期', safe_str(quote_data.get('date', ''))],
        ['有效期', '30天', '状态', '待确认'],
    ]
    info_table = Table(info_data, colWidths=[25*mm, 50*mm, 25*mm, 75*mm])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (2, 0), (2, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (1, 0), (1, -1), XOMETRY_DARK),
        ('TEXTCOLOR', (3, 0), (3, -1), XOMETRY_DARK),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 8*mm))
    
    # ========== 价格展示区 ==========
    total_price = float(quote_data.get('total_price', 0))
    unit_price = float(quote_data.get('unit_price', 0))
    quantity = int(quote_data.get('quantity', 1))
    
    price_box = Table(
        [[Paragraph(f'¥{total_price:,.2f}', styles['price'])],
         [Paragraph(f'总价 · {quantity}件 · ¥{unit_price:,.2f}/件', styles['price_label'])]],
        colWidths=[175*mm],
        rowHeights=[18*mm, 8*mm]
    )
    price_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), XOMETRY_LIGHT),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(price_box)
    elements.append(Spacer(1, 8*mm))
    
    # ========== 零件信息区 ==========
    elements.append(Paragraph('零件信息', styles['section']))
    
    part_data = [
        ['图号', safe_str(quote_data.get('drawing_no', '')), '零件名', safe_str(quote_data.get('part_name', ''))],
        ['材料', safe_str(quote_data.get('material', '')), '数量', f"{quantity}件"],
        ['尺寸', safe_str(quote_data.get('dimensions', '')), '重量', f"{float(quote_data.get('weight', 0)):,.2f} kg"],
    ]
    part_table = Table(part_data, colWidths=[25*mm, 55*mm, 25*mm, 70*mm])
    part_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (2, 0), (2, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (1, 0), (1, -1), XOMETRY_DARK),
        ('TEXTCOLOR', (3, 0), (3, -1), XOMETRY_DARK),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BACKGROUND', (0, 0), (-1, -1), white),
        ('BOX', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(part_table)
    elements.append(Spacer(1, 6*mm))
    
    # ========== 加工参数区 ==========
    elements.append(Paragraph('加工参数', styles['section']))
    
    confidence = int(float(quote_data.get('confidence', 0.85)) * 100)
    param_data = [
        ['表面处理', safe_str(quote_data.get('surface_finish', '')), '精度', safe_str(quote_data.get('tolerance', ''))],
        ['置信度', f'{confidence}%', '交期', '7-10个工作日'],
    ]
    param_table = Table(param_data, colWidths=[25*mm, 55*mm, 25*mm, 70*mm])
    param_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (2, 0), (2, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (1, 0), (1, -1), XOMETRY_DARK),
        ('TEXTCOLOR', (3, 0), (3, -1), XOMETRY_DARK),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BACKGROUND', (0, 0), (-1, -1), white),
        ('BOX', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(param_table)
    elements.append(Spacer(1, 6*mm))
    
    # ========== 费用明细区 ==========
    elements.append(Paragraph('费用明细', styles['section']))
    
    material_cost = float(quote_data.get('material_cost', 0))
    machining_cost = float(quote_data.get('machining_cost', 0))
    surface_cost = float(quote_data.get('surface_cost', 0))
    overhead_cost = float(quote_data.get('overhead_cost', 0))
    subtotal = material_cost + machining_cost + surface_cost
    
    cost_header = [['项目', '说明', '金额']]
    cost_data = [
        ['材料费', f"{safe_str(quote_data.get('material', ''))} · {float(quote_data.get('weight', 0)):,.2f}kg · 含10%损耗", f'¥{material_cost:,.2f}'],
        ['加工费', f"铣削+钻孔攻丝 · {quantity}件{'95折' if quantity >= 10 else ''}", f'¥{machining_cost:,.2f}'],
        ['表面处理', f"{safe_str(quote_data.get('surface_finish', ''))} · {float(quote_data.get('area', 0)):,.2f} dm²", f'¥{surface_cost:,.2f}'],
        ['管理费', '综合管理费 15%', f'¥{overhead_cost:,.2f}'],
    ]
    cost_table = Table(cost_header + cost_data, colWidths=[35*mm, 90*mm, 50*mm])
    cost_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        # 表头
        ('BACKGROUND', (0, 0), (-1, 0), XOMETRY_DARK),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        # 数据
        ('TEXTCOLOR', (0, 1), (-1, -1), XOMETRY_DARK),
        ('ALIGN', (0, 0), (1, -1), 'LEFT'),
        ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
        # 边框
        ('BOX', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('LINEBELOW', (0, 0), (-1, 0), 1, XOMETRY_DARK),
        ('INNERGRID', (0, 1), (-1, -1), 0.5, XOMETRY_BORDER),
        # 内边距
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(cost_table)
    elements.append(Spacer(1, 6*mm))
    
    # ========== 总计区 ==========
    total_data = [
        ['小计', f'¥{subtotal:,.2f}'],
        ['单件总价', f'¥{unit_price:,.2f}'],
        [f'批量总价 ({quantity}件)', f'¥{total_price:,.2f}'],
    ]
    total_table = Table(total_data, colWidths=[125*mm, 50*mm])
    total_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, 1), 9),
        ('FONTSIZE', (0, 2), (-1, 2), 11),
        ('TEXTCOLOR', (0, 0), (0, -1), XOMETRY_GRAY),
        ('TEXTCOLOR', (1, 0), (1, 1), XOMETRY_DARK),
        ('TEXTCOLOR', (1, 2), (1, 2), XOMETRY_BLUE),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('BACKGROUND', (0, 2), (-1, 2), XOMETRY_LIGHT),
        ('BOX', (0, 0), (-1, -1), 0.5, XOMETRY_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(total_table)
    elements.append(Spacer(1, 10*mm))
    
    # ========== 底部信息区 ==========
    line_table2 = Table([['']], colWidths=[175*mm], rowHeights=[1])
    line_table2.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), XOMETRY_BORDER),
    ]))
    elements.append(line_table2)
    elements.append(Spacer(1, 3*mm))
    
    footer_data = [
        ['靠谱CNC智能报价系统 · powered by OpenClaw'],
        ['报价有效期30天 · 确认后7-10个工作日交货'],
        ['如有疑问请联系：海狸🦫'],
    ]
    footer_table = Table(footer_data, colWidths=[175*mm])
    footer_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT_NAME if REGISTERED_FONT else 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), XOMETRY_GRAY),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    elements.append(footer_table)
    
    # 生成PDF
    try:
        doc.build(elements)
    except Exception as e:
        raise Exception(f"PDF生成失败: {str(e)}")
    
    return clean_output_path

# ============== 测试 ==============
if __name__ == '__main__':
    test_data = {
        'quote_id': 'QT20260326170001',
        'date': '2026年3月26日',
        'drawing_no': 'C-898-006672-00-001',
        'part_name': 'SC-120大底板',
        'dimensions': '914 × 964 × 8 mm',
        'material': 'Q235',
        'quantity': 10,
        'surface_finish': '发黑',
        'tolerance': 'GB/T 1804-m',
        'volume': 5866.22,
        'weight': 45.76,
        'area': 153.44,
        'material_cost': 301.99,
        'machining_cost': 266.00,
        'surface_cost': 61.38,
        'overhead_cost': 94.41,
        'unit_price': 723.77,
        'total_price': 7237.74,
        'confidence': 0.85,
    }
    
    output = generate_quote_pdf(test_data, '/tmp/test_quote_xometry_fixed.pdf')
    print(f"✅ Xometry风格PDF已生成: {output}")