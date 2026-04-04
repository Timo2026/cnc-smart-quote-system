#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MiniMax Token Plan 用量查询
"""

import requests
from datetime import datetime

API_KEY = "sk-cp-cfzrvBtQDaD3QmX1qTa3O8b9lVbqO29j-s5c2ubTRESdg2tON0Zx7b3auo6_Fpc2bVTdSOYjF3NWdNIMga0kj-qYwzbr9WVNfq9JV6X7pYV45BBaO-9mZgk"

def query_usage():
    """查询Token Plan用量"""
    response = requests.get(
        'https://www.minimaxi.com/v1/api/openplatform/coding_plan/remains',
        headers={
            'Authorization': f'Bearer {API_KEY}',
            'Content-Type': 'application/json'
        },
        timeout=10
    )
    
    if response.status_code == 200:
        data = response.json()
        models = data.get('model_remains', [])
        
        print("=" * 60)
        print("MiniMax Token Plan 用量报告")
        print("=" * 60)
        
        for model in models:
            name = model.get('model_name', 'Unknown')
            current_usage = model.get('current_interval_usage_count', 0)
            current_total = model.get('current_interval_total_count', 0)
            remains_time = model.get('remains_time', 0)
            
            weekly_usage = model.get('current_weekly_usage_count', 0)
            weekly_total = model.get('current_weekly_total_count', 0)
            
            # 计算剩余时间（小时）
            remains_hours = remains_time / 1000 / 3600
            
            print(f"\n模型: {name}")
            print(f"  5小时窗口: {current_usage}/{current_total}")
            print(f"  周额度: {weekly_usage}/{weekly_total}")
            
            if current_total > 0:
                percent = (current_usage / current_total) * 100
                print(f"  使用率: {percent:.1f}%")
            
            if remains_time > 0:
                print(f"  重置倒计时: {remains_hours:.1f}小时")
        
        print("\n" + "=" * 60)
        return data
    else:
        print(f"查询失败: {response.status_code}")
        print(response.text)
        return None

if __name__ == "__main__":
    query_usage()