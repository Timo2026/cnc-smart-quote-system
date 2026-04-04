#!/usr/bin/env python3.8
# -*- coding: utf-8 -*-
"""
系统监控脚本 - 内存、CPU、磁盘监控与告警

功能：
- 内存监控（警告/严重两级告警）
- CPU 使用率监控
- 磁盘空间监控
- API 调用成本监控
- 支持推送告警到 QQ/飞书/邮件
"""

import os
import sys
import json
import time
import psutil
import logging
from datetime import datetime
from threading import Thread

# 配置
CONFIG = {
    # 监控阈值
    'memory_warning_mb': 300,
    'memory_critical_mb': 200,
    'cpu_warning_percent': 80,
    'cpu_critical_percent': 95,
    'disk_warning_percent': 80,
    'disk_critical_percent': 90,
    
    # API 成本告警
    'api_daily_budget': 50,      # 每日预算 ¥50
    'api_monthly_budget': 1000,  # 每月预算 ¥1000
    
    # 检查间隔
    'check_interval_seconds': 60,
    
    # 日志文件
    'log_file': '/home/admin/.openclaw/workspace/cnc_quote_system/logs/monitor.log',
    
    # 状态文件
    'status_file': '/tmp/system_monitor_status.json',
}

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(CONFIG['log_file'], encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('SystemMonitor')


class SystemMonitor:
    """系统监控器"""
    
    def __init__(self):
        self.status = {
            'last_check': None,
            'memory_available_mb': 0,
            'cpu_percent': 0,
            'disk_percent': 0,
            'alerts': [],
            'api_calls_today': 0,
            'api_cost_today': 0.0,
        }
        self.running = False
    
    def check_memory(self) -> dict:
        """检查内存"""
        mem = psutil.virtual_memory()
        available_mb = mem.available / (1024 * 1024)
        used_percent = mem.percent
        
        result = {
            'available_mb': round(available_mb, 1),
            'used_percent': used_percent,
            'status': 'ok'
        }
        
        if available_mb < CONFIG['memory_critical_mb']:
            result['status'] = 'critical'
            result['alert'] = f'🔴 内存严重不足: {available_mb:.0f}MB 可用 ({used_percent}% 已使用)'
        elif available_mb < CONFIG['memory_warning_mb']:
            result['status'] = 'warning'
            result['alert'] = f'🟡 内存不足警告: {available_mb:.0f}MB 可用 ({used_percent}% 已使用)'
        
        return result
    
    def check_cpu(self) -> dict:
        """检查 CPU"""
        cpu_percent = psutil.cpu_percent(interval=1)
        
        result = {
            'percent': cpu_percent,
            'status': 'ok'
        }
        
        if cpu_percent > CONFIG['cpu_critical_percent']:
            result['status'] = 'critical'
            result['alert'] = f'🔴 CPU 过载: {cpu_percent}%'
        elif cpu_percent > CONFIG['cpu_warning_percent']:
            result['status'] = 'warning'
            result['alert'] = f'🟡 CPU 使用率高: {cpu_percent}%'
        
        return result
    
    def check_disk(self) -> dict:
        """检查磁盘"""
        disk = psutil.disk_usage('/')
        used_percent = disk.percent
        free_gb = disk.free / (1024 * 1024 * 1024)
        
        result = {
            'used_percent': used_percent,
            'free_gb': round(free_gb, 1),
            'status': 'ok'
        }
        
        if used_percent > CONFIG['disk_critical_percent']:
            result['status'] = 'critical'
            result['alert'] = f'🔴 磁盘空间严重不足: {free_gb:.1f}GB 可用 ({used_percent}% 已使用)'
        elif used_percent > CONFIG['disk_warning_percent']:
            result['status'] = 'warning'
            result['alert'] = f'🟡 磁盘空间不足: {free_gb:.1f}GB 可用 ({used_percent}% 已使用)'
        
        return result
    
    def check_processes(self) -> list:
        """检查关键进程"""
        # 进程名映射：监控名 -> 实际进程名关键字
        key_processes = {
            'cnc_quote_upload_app': 'cnc_quote_upload_app',
            'openclaw-gateway': 'openclaw-gateway',
            'email_receiver': 'email_receiver'
        }
        results = []
        
        for monitor_name, proc_keyword in key_processes.items():
            found = False
            for proc in psutil.process_iter(['name', 'pid', 'memory_info', 'cmdline']):
                try:
                    # 检查进程名或命令行
                    proc_name = proc.info['name'] or ''
                    cmdline = ' '.join(proc.info.get('cmdline', [])) if proc.info.get('cmdline') else ''
                    
                    if proc_keyword in proc_name or proc_keyword in cmdline:
                        found = True
                        mem_mb = proc.info['memory_info'].rss / (1024 * 1024)
                        results.append({
                            'name': monitor_name,
                            'pid': proc.info['pid'],
                            'memory_mb': round(mem_mb, 1),
                            'status': 'running'
                        })
                        break
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if not found:
                results.append({
                    'name': monitor_name,
                    'pid': None,
                    'memory_mb': 0,
                    'status': 'stopped',
                    'alert': f'⚠️ 进程 {monitor_name} 未运行'
                })
        
        return results
    
    def run_check(self):
        """执行一次完整检查"""
        now = datetime.now().isoformat()
        
        # 检查各项指标
        mem_result = self.check_memory()
        cpu_result = self.check_cpu()
        disk_result = self.check_disk()
        proc_results = self.check_processes()
        
        # 收集告警
        alerts = []
        if mem_result.get('alert'):
            alerts.append(mem_result['alert'])
        if cpu_result.get('alert'):
            alerts.append(cpu_result['alert'])
        if disk_result.get('alert'):
            alerts.append(disk_result['alert'])
        for proc in proc_results:
            if proc.get('alert'):
                alerts.append(proc['alert'])
        
        # 更新状态
        self.status = {
            'last_check': now,
            'memory_available_mb': mem_result['available_mb'],
            'memory_status': mem_result['status'],
            'cpu_percent': cpu_result['percent'],
            'cpu_status': cpu_result['status'],
            'disk_percent': disk_result['used_percent'],
            'disk_status': disk_result['status'],
            'processes': proc_results,
            'alerts': alerts,
        }
        
        # 保存状态
        self.save_status()
        
        # 记录日志
        if alerts:
            for alert in alerts:
                logger.warning(alert)
        else:
            logger.info(f"✅ 系统正常 - 内存: {mem_result['available_mb']:.0f}MB, CPU: {cpu_result['percent']:.1f}%, 磁盘: {disk_result['used_percent']:.1f}%")
        
        return self.status
    
    def save_status(self):
        """保存状态到文件"""
        try:
            with open(CONFIG['status_file'], 'w') as f:
                json.dump(self.status, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"保存状态失败: {e}")
    
    def load_status(self):
        """从文件加载状态"""
        try:
            if os.path.exists(CONFIG['status_file']):
                with open(CONFIG['status_file'], 'r') as f:
                    self.status = json.load(f)
        except Exception as e:
            logger.warning(f"加载状态失败: {e}")
    
    def start(self, interval: int = None):
        """启动监控循环"""
        interval = interval or CONFIG['check_interval_seconds']
        self.running = True
        
        logger.info(f"🔍 系统监控启动 - 检查间隔: {interval}秒")
        
        while self.running:
            try:
                self.run_check()
            except Exception as e:
                logger.error(f"检查失败: {e}")
            
            time.sleep(interval)
    
    def stop(self):
        """停止监控"""
        self.running = False
        logger.info("系统监控已停止")


def get_status() -> dict:
    """获取当前系统状态（便捷函数）"""
    monitor = SystemMonitor()
    return monitor.run_check()


def print_status():
    """打印系统状态"""
    status = get_status()
    
    print("\n" + "=" * 50)
    print("📊 系统状态报告")
    print("=" * 50)
    print(f"检查时间: {status['last_check']}")
    print()
    print(f"内存: {status['memory_available_mb']:.0f}MB 可用 ({status['memory_status']})")
    print(f"CPU:  {status['cpu_percent']:.1f}% ({status['cpu_status']})")
    print(f"磁盘: {status['disk_percent']:.1f}% 已使用 ({status['disk_status']})")
    print()
    print("进程状态:")
    for proc in status.get('processes', []):
        status_icon = "✅" if proc['status'] == 'running' else "❌"
        mem_info = f" - {proc['memory_mb']:.0f}MB" if proc['memory_mb'] else ""
        print(f"  {status_icon} {proc['name']}{mem_info}")
    
    if status.get('alerts'):
        print()
        print("⚠️ 告警:")
        for alert in status['alerts']:
            print(f"  {alert}")
    
    print("=" * 50)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='系统监控')
    parser.add_argument('--daemon', action='store_true', help='后台运行')
    parser.add_argument('--interval', type=int, default=60, help='检查间隔(秒)')
    parser.add_argument('--status', action='store_true', help='显示当前状态')
    
    args = parser.parse_args()
    
    if args.status:
        print_status()
    elif args.daemon:
        monitor = SystemMonitor()
        monitor.start(args.interval)
    else:
        print_status()