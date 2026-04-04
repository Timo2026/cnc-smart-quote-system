#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单XLSX生成器
生成可编辑的Excel格式报价单

作者: 海狸 🦫
"""

import os
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter


class QuoteXLSXGenerator:
    """报价单XLSX生成器"""
    
    def __init__(self):
        self.header_font = Font(bold=True, size=12)
        self.title_font = Font(bold=True, size=16)
        self.normal_font = Font(size=10)
        self.price_font = Font(bold=True, size=12, color="006400")
        
        self.header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        self.header_font_white = Font(bold=True, size=11, color="FFFFFF")
        
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
    
    def generate(self, quote_result: dict, output_path: str) -> str:
        """
        生成XLSX报价单
        
        Args:
            quote_result: 报价结果字典
            output_path: 输出文件路径
            
        Returns:
            生成的XLSX文件路径
        """
        wb = openpyxl.Workbook()
        
        # Sheet 1: 报价单
        ws = wb.active
        ws.title = "报价单"
        
        # 设置列宽
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 25
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        
        row = 1
        
        # 1. 标题
        ws.merge_cells('A1:D1')
        ws['A1'] = "🦫 CNC智能报价单"
        ws['A1'].font = self.title_font
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 30
        row += 2
        
        # 2. 基本信息
        ws.merge_cells(f'A{row}:D{row}')
        ws[f'A{row}'] = "📋 基本信息"
        ws[f'A{row}'].font = self.header_font
        ws[f'A{row}'].fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
        row += 1
        
        basic_info = [
            ('订单号', quote_result.get('order_id', 'N/A')),
            ('零件名称', quote_result.get('part_name', 'N/A')),
            ('材料', quote_result.get('material', 'N/A')),
            ('数量', f"{quote_result.get('quantity', 1)}件"),
            ('精度', quote_result.get('tolerance', 'N/A')),
            ('表面处理', quote_result.get('surface', '本色')),
            ('Ra', f"Ra {quote_result.get('ra', 3.2)}"),
        ]
        
        for label, value in basic_info:
            ws[f'A{row}'] = label
            ws[f'A{row}'].font = self.normal_font
            ws[f'A{row}'].alignment = Alignment(horizontal='right')
            ws[f'B{row}'] = value
            ws[f'B{row}'].font = self.normal_font
            row += 1
        
        row += 1
        
        # 3. 尺寸参数
        if quote_result.get('volume_cm3') or quote_result.get('area_cm2'):
            ws.merge_cells(f'A{row}:D{row}')
            ws[f'A{row}'] = "📐 尺寸参数"
            ws[f'A{row}'].font = self.header_font
            ws[f'A{row}'].fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
            row += 1
            
            if quote_result.get('volume_cm3'):
                ws[f'A{row}'] = '体积'
                ws[f'B{row}'] = f"{quote_result['volume_cm3']:.4f} cm³"
                row += 1
            
            if quote_result.get('area_cm2'):
                ws[f'A{row}'] = '表面积'
                ws[f'B{row}'] = f"{quote_result['area_cm2']:.2f} cm²"
                row += 1
            
            if quote_result.get('dimensions'):
                dims = quote_result['dimensions']
                ws[f'A{row}'] = '尺寸'
                ws[f'B{row}'] = f"{dims[0]:.1f} × {dims[1]:.1f} × {dims[2]:.1f} mm"
                row += 1
            
            row += 1
        
        # 4. 费用明细
        ws.merge_cells(f'A{row}:D{row}')
        ws[f'A{row}'] = "💰 费用明细"
        ws[f'A{row}'].font = self.header_font
        ws[f'A{row}'].fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
        row += 1
        
        # 表头
        for col, header in enumerate(['项目', '金额(元)'], 1):
            cell = ws.cell(row=row, column=col)
            cell.value = header
            cell.font = self.header_font_white
            cell.fill = self.header_fill
            cell.border = self.border
            cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # 费用数据
        total_price = quote_result.get('total_price', 0)
        quantity = quote_result.get('quantity', 1)
        unit_price = total_price / quantity if quantity > 0 else total_price
        
        costs = [
            ('材料费', quote_result.get('material_cost', 0)),
            ('加工费', quote_result.get('machining_cost', 0)),
            ('表面处理', quote_result.get('surface_cost', 0)),
        ]
        
        for label, value in costs:
            ws[f'A{row}'] = label
            ws[f'A{row}'].border = self.border
            ws[f'B{row}'] = value
            ws[f'B{row}'].number_format = '¥#,##0.00'
            ws[f'B{row}'].border = self.border
            row += 1
        
        # 总计
        ws[f'A{row}'] = '总计'
        ws[f'A{row}'].font = self.price_font
        ws[f'A{row}'].border = self.border
        ws[f'B{row}'] = total_price
        ws[f'B{row}'].number_format = '¥#,##0.00'
        ws[f'B{row}'].font = self.price_font
        ws[f'B{row}'].border = self.border
        row += 1
        
        # 单价
        ws[f'A{row}'] = '单价'
        ws[f'A{row}'].border = self.border
        ws[f'B{row}'] = unit_price
        ws[f'B{row}'].number_format = '¥#,##0.00/件'
        ws[f'B{row}'].border = self.border
        row += 2
        
        # 5. 交期
        lead_time = quote_result.get('lead_time_days', 3)
        ws[f'A{row}'] = '⏱️ 交期'
        ws[f'B{row}'] = f"{lead_time}个工作日"
        row += 2
        
        # 6. AI工艺分析
        if quote_result.get('ai_analysis'):
            ws.merge_cells(f'A{row}:D{row}')
            ws[f'A{row}'] = "🔧 AI工艺分析"
            ws[f'A{row}'].font = self.header_font
            row += 1
            
            for analysis in quote_result['ai_analysis'][:5]:
                ws[f'A{row}'] = f"• {analysis}"
                ws.merge_cells(f'A{row}:D{row}')
                row += 1
        
        row += 1
        
        # 7. 页脚
        ws[f'A{row}'] = f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | 🦫 CNC智能报价系统 v2.1"
        ws[f'A{row}'].font = Font(size=8, italic=True, color="808080")
        
        # 保存
        wb.save(output_path)
        
        return output_path


# 测试
if __name__ == "__main__":
    generator = QuoteXLSXGenerator()
    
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
    
    output = "/home/admin/.openclaw/workspace/cnc_quote_system/output/xlsx/test_quote.xlsx"
    generator.generate(test_quote, output)
    print(f"✅ XLSX已生成: {output}")