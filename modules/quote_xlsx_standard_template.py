#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单XLSX生成器 - 标准模板版
基于专业报价模板设计，设为永久固定模板

作者: 海狸 🦫
版本: v3.0-standard
"""

import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
from datetime import datetime

# 颜色定义
BLUE = "0066CC"
LIGHT_BLUE = "E6F3FF"
GRAY = "F5F5F5"
GREEN = "28A745"


class StandardQuoteXLSXGenerator:
    """标准报价单XLSX生成器"""
    
    def __init__(self):
        self.thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
    
    def generate(self, quote: dict, output: str) -> str:
        """生成标准报价单XLSX"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "报价单"
        
        # 设置列宽
        col_widths = [15, 20, 15, 12, 12, 15, 15]
        for i, width in enumerate(col_widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = width
        
        row = 1
        
        # ========== 标题 ==========
        ws.merge_cells('A1:G1')
        ws['A1'] = f"报价 {quote.get('order_id', 'N/A')}"
        ws['A1'].font = Font(size=20, bold=True, color=BLUE)
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 30
        row += 2
        
        # ========== 客户信息 ==========
        ws[f'A{row}'] = "客户信息"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        customer_fields = [
            ('客户', quote.get('customer_name', '')),
            ('联系人', quote.get('contact', '')),
            ('联系电话', quote.get('phone', '')),
            ('收货地址', quote.get('shipping_address', '')),
        ]
        
        for label, value in customer_fields:
            ws[f'A{row}'] = label
            ws[f'A{row}'].fill = PatternFill(start_color=GRAY, end_color=GRAY, fill_type="solid")
            ws[f'B{row}'] = value
            row += 1
        
        row += 1
        
        # ========== 报价信息 ==========
        ws[f'A{row}'] = "报价信息"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        ws[f'A{row}'] = '报价编号'
        ws[f'B{row}'] = quote.get('order_id', '')
        ws[f'D{row}'] = '报价日期'
        ws[f'E{row}'] = datetime.now().strftime('%Y-%m-%d')
        row += 1
        
        ws[f'A{row}'] = '预计发货日期'
        ws[f'B{row}'] = quote.get('shipping_date', '待确认')
        row += 2
        
        # ========== 产品明细表 ==========
        ws[f'A{row}'] = "产品明细"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        # 表头
        headers = ['项目', '零件号码', '数量', '单价', 'VAT', '单价(含税)', '总价(含税)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color=BLUE, end_color=BLUE, fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
            cell.border = self.thin_border
        row += 1
        
        # 产品数据
        unit_price = quote.get('unit_price', 0)
        quantity = quote.get('quantity', 1)
        vat_rate = 0.13
        unit_price_vat = unit_price * (1 + vat_rate)
        total_price = unit_price_vat * quantity
        
        product_data = [
            1,
            quote.get('part_name', ''),
            quantity,
            unit_price,
            '13.0%',
            unit_price_vat,
            total_price,
        ]
        
        for col, value in enumerate(product_data, 1):
            cell = ws.cell(row=row, column=col)
            cell.value = value
            cell.border = self.thin_border
            cell.alignment = Alignment(horizontal='center' if col <= 3 else 'right')
            if col in [4, 6, 7]:
                cell.number_format = '¥#,##0.00'
        row += 2
        
        # ========== 零件详情 ==========
        ws[f'A{row}'] = "零件详情"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        dims = quote.get('dimensions', (0, 0, 0))
        part_details = [
            ('零件名称', quote.get('part_name', '')),
            ('边框', f"{dims[0]}mm × {dims[1]}mm × {dims[2]}mm"),
            ('工艺', 'CNC加工'),
            ('材料', quote.get('material', '')),
            ('后处理', quote.get('surface', '本色')),
            ('公差', quote.get('tolerance', 'ISO 2768 - 中等')),
            ('表面粗糙度', f"Ra {quote.get('ra', 3.2)}μm"),
            ('备注', quote.get('notes', '')),
        ]
        
        for label, value in part_details:
            ws[f'A{row}'] = label
            ws[f'A{row}'].fill = PatternFill(start_color=LIGHT_BLUE, end_color=LIGHT_BLUE, fill_type="solid")
            ws[f'B{row}'] = value
            row += 1
        
        row += 1
        
        # ========== 报价汇总 ==========
        ws[f'A{row}'] = "报价汇总"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        total_vat = total_price - (unit_price * quantity)
        
        summary_data = [
            ('Parts', f"1 Parts, {quantity} Pieces"),
            ('VAT', total_vat),
            ('订单总净额', unit_price * quantity),
            ('订单总额（含VAT）', total_price),
        ]
        
        for label, value in summary_data:
            ws[f'A{row}'] = label
            ws[f'B{row}'] = value
            if isinstance(value, (int, float)):
                ws[f'B{row}'].number_format = '¥#,##0.00'
            row += 1
        
        # 总价行高亮
        ws[f'A{row-1}'].fill = PatternFill(start_color=GREEN, end_color=GREEN, fill_type="solid")
        ws[f'A{row-1}'].font = Font(bold=True, color="FFFFFF")
        ws[f'B{row-1}'].fill = PatternFill(start_color=GREEN, end_color=GREEN, fill_type="solid")
        ws[f'B{row-1}'].font = Font(bold=True, color="FFFFFF")
        
        row += 1
        
        # ========== 注意事项 ==========
        ws[f'A{row}'] = "注意事项"
        ws[f'A{row}'].font = Font(size=12, bold=True, color=BLUE)
        row += 1
        
        notes = [
            "- 此报价自生成之日起30天内有效",
            "- 由易生锈材料制成的零件可能会涂防锈剂",
        ]
        
        for note in notes:
            ws[f'A{row}'] = note
            ws[f'A{row}'].font = Font(size=8, color="666666")
            row += 1
        
        # 保存
        wb.save(output)
        
        return output


# 测试
if __name__ == "__main__":
    gen = StandardQuoteXLSXGenerator()
    
    test_quote = {
        'order_id': 'E-C1168464-TEST',
        'part_name': '20200000363盖板.STEP',
        'material': '铝合金 - 6061',
        'quantity': 3,
        'unit_price': 115.03,
        'surface': '阳极氧化(黑色)',
        'tolerance': 'ISO 2768 - 中等',
        'ra': 3.2,
        'dimensions': (27.0, 27.0, 4.0),
    }
    
    output = '/home/admin/.openclaw/workspace/cnc_quote_system/output/xlsx/standard_template_test.xlsx'
    gen.generate(test_quote, output)
    print(f"✅ 标准模板XLSX已生成: {output}")