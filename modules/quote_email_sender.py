#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC报价单邮件发送器
通过SMTP发送报价单到用户邮箱

作者: 海狸 🦫
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import Optional, List


class QuoteEmailSender:
    """报价单邮件发送器"""
    
    def __init__(self, smtp_server: str = None, smtp_port: int = 587,
                 username: str = None, password: str = None):
        """
        初始化邮件发送器
        
        Args:
            smtp_server: SMTP服务器地址
            smtp_port: SMTP端口
            username: 邮箱用户名
            password: 邮箱密码/授权码
        """
        self.smtp_server = smtp_server or os.getenv('SMTP_SERVER', 'smtp.qq.com')
        self.smtp_port = smtp_port or int(os.getenv('SMTP_PORT', '587'))
        self.username = username or os.getenv('SMTP_USERNAME', '')
        self.password = password or os.getenv('SMTP_PASSWORD', '')
    
    def send(self, to_email: str, quote_result: dict,
             pdf_path: str = None, xlsx_path: str = None) -> dict:
        """
        发送报价单到邮箱
        
        Args:
            to_email: 目标邮箱
            quote_result: 报价结果
            pdf_path: PDF文件路径
            xlsx_path: XLSX文件路径
            
        Returns:
            发送结果 {'success': bool, 'message': str}
        """
        if not self.username or not self.password:
            return {
                'success': False,
                'message': '邮件服务未配置，请联系管理员'
            }
        
        try:
            # 构建邮件
            msg = MIMEMultipart()
            msg['From'] = self.username
            msg['To'] = to_email
            msg['Subject'] = f"CNC报价单 - {quote_result.get('order_id', 'N/A')}"
            
            # 邮件正文
            body = self._build_email_body(quote_result)
            msg.attach(MIMEText(body, 'html', 'utf-8'))
            
            # 添加PDF附件
            if pdf_path and os.path.exists(pdf_path):
                with open(pdf_path, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    filename = f"{quote_result.get('order_id', 'quote')}.pdf"
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename="{filename}"'
                    )
                    msg.attach(part)
            
            # 添加XLSX附件
            if xlsx_path and os.path.exists(xlsx_path):
                with open(xlsx_path, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    filename = f"{quote_result.get('order_id', 'quote')}.xlsx"
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename="{filename}"'
                    )
                    msg.attach(part)
            
            # 发送邮件
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)
            
            return {
                'success': True,
                'message': f'报价单已发送到 {to_email}'
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'邮件发送失败: {str(e)}'
            }
    
    def _build_email_body(self, quote_result: dict) -> str:
        """构建邮件正文HTML"""
        order_id = quote_result.get('order_id', 'N/A')
        part_name = quote_result.get('part_name', 'N/A')
        material = quote_result.get('material', 'N/A')
        quantity = quote_result.get('quantity', 1)
        total_price = quote_result.get('total_price', 0)
        lead_time = quote_result.get('lead_time_days', 3)
        
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .header {{ background-color: #4472C4; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .info-table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                .info-table td {{ border: 1px solid #ddd; padding: 10px; }}
                .info-table td:first-child {{ background-color: #f5f5f5; width: 30%; }}
                .price {{ font-size: 24px; color: #006400; font-weight: bold; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; color: #888; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🦫 CNC智能报价单</h1>
            </div>
            <div class="content">
                <p>尊敬的客户：</p>
                <p>您好！附件是您的CNC报价单，请查收。</p>
                
                <table class="info-table">
                    <tr><td>订单号</td><td>{order_id}</td></tr>
                    <tr><td>零件名称</td><td>{part_name}</td></tr>
                    <tr><td>材料</td><td>{material}</td></tr>
                    <tr><td>数量</td><td>{quantity}件</td></tr>
                    <tr><td>总价</td><td class="price">¥{total_price:.2f}</td></tr>
                    <tr><td>交期</td><td>{lead_time}个工作日</td></tr>
                </table>
                
                <p>如有疑问，请回复本邮件。</p>
                
                <div class="footer">
                    <p>此致</p>
                    <p>🦫 CNC智能报价系统 v2.1</p>
                    <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return html


# 测试
if __name__ == "__main__":
    sender = QuoteEmailSender()
    
    test_quote = {
        'order_id': 'ORD-20260402-TEST',
        'part_name': '测试零件',
        'material': '304不锈钢',
        'quantity': 1,
        'total_price': 239.17,
        'lead_time_days': 3,
    }
    
    result = sender.send(
        to_email='test@example.com',
        quote_result=test_quote,
        pdf_path='/home/admin/.openclaw/workspace/cnc_quote_system/output/pdf/test_quote.pdf',
        xlsx_path='/home/admin/.openclaw/workspace/cnc_quote_system/output/xlsx/test_quote.xlsx'
    )
    
    print(f"发送结果: {result}")