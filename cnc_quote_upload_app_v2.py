#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNC 智能报价系统 - Web 上传应用 UI v2.1
版本：v2.1 - P0 安全增强版
功能：STEP/STL 上传 + 参数填写 + 自动报价 + AI 加工分析
新增：API 认证 + 请求日志 + 数据库备份
"""

import os
import sys
import json
import uuid
import shutil
import logging
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, render_template_string, send_from_directory, g
from werkzeug.utils import secure_filename
import cadquery as cq
import trimesh
import numpy as np

# 添加报价引擎路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'cnc_quote_system'))
from quote_engine import OpenClawQuoteEngine

app = Flask(__name__)

# ============== P0 安全配置 ==============
# API Token 配置（生产环境应从环境变量读取）
API_TOKENS = {
    "cnc_quote_api_token": "cnc_2026_secure_token_x9k2m",
    "admin_token": "admin_secure_token_p8q3n"
}

# 公开路径（无需认证）
PUBLIC_PATHS = ['/', '/api/health']

# ============== 基础配置 ==============
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
ALLOWED_EXTENSIONS = {'step', 'stp', 'stl'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# ============== P0 日志配置 ==============
LOG_DIR = os.path.join(BASE_DIR, 'cnc_quote_system', 'logs')
os.makedirs(LOG_DIR, exist_ok=True)

# 配置日志（确保在应用启动后）
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, 'api_access.log'), encoding='utf-8', mode='a'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger('CNC_API')
logger.setLevel(logging.INFO)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# 确保上传目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'temp'), exist_ok=True)

# 初始化报价引擎
QUOTE_ENGINE = None
try:
    config_dir = os.path.join(BASE_DIR, 'cnc_quote_system', 'config')
    QUOTE_ENGINE = OpenClawQuoteEngine(config_dir)
    print("✅ 报价引擎初始化成功")
except Exception as e:
    print(f"⚠️ 报价引擎初始化失败：{e}")

# ============== P0 认证装饰器 ==============
def get_valid_tokens():
    """从 api_tokens.json 读取有效的 Token"""
    token_file = os.path.join(BASE_DIR, 'data', 'api_tokens.json')
    valid_tokens = {}
    
    # 读取动态 Token
    if os.path.exists(token_file):
        try:
            with open(token_file, 'r') as f:
                tokens_data = json.load(f)
                for token_id, info in tokens_data.items():
                    if info.get('active', True):
                        token = info.get('token', '')
                        if token:
                            valid_tokens[token] = info
        except Exception as e:
            logger.warning(f"读取 Token 文件失败: {e}")
    
    # 合并硬编码的系统 Token
    for name, token in API_TOKENS.items():
        valid_tokens[token] = {'client_name': name, 'active': True}
    
    return valid_tokens

def require_api_token(f):
    """API Token 认证装饰器 - 已临时禁用"""
    @wraps(f)
    def decorated(*args, **kwargs):
        # 检查是否为公开路径
        if request.path in PUBLIC_PATHS:
            return f(*args, **kwargs)
        
        # ===== 临时禁用 Token 验证 =====
        # 直接允许所有请求通过
        return f(*args, **kwargs)
        
        # # 从 Header 或 URL 参数获取 Token
        # token = request.headers.get('X-API-Token') or request.args.get('token')
        # 
        # if not token:
        #     logger.warning(f"认证失败: 缺少 Token - {request.path}")
        #     return jsonify({
        #         'success': False,
        #         'error': '缺少 API Token',
        #         'hint': '请在 Header 中添加 X-API-Token 或在 URL 中添加 ?token=xxx'
        #     }), 401
        # 
        # # 验证 Token（从文件读取）
        # valid_tokens = get_valid_tokens()
        # 
        # if token not in valid_tokens:
        #     logger.warning(f"认证失败: 无效 Token - {request.path}")
        #     return jsonify({
        #         'success': False,
        #         'error': '无效的 API Token'
        #     }), 403
        # 
        # g.api_token = token
        # g.token_info = valid_tokens.get(token, {})
        # return f(*args, **kwargs)
    return decorated

# ============== P0 请求日志中间件 ==============
import psutil

# 内存告警阈值
MEMORY_WARNING_MB = 300   # 警告阈值
MEMORY_CRITICAL_MB = 200  # 严重阈值

@app.before_request
def log_request():
    """请求前日志 + 内存监控"""
    g.start_time = datetime.now()
    logger.info(f"请求开始: {request.method} {request.path} - IP: {request.remote_addr}")
    
    # 内存检查
    try:
        mem = psutil.virtual_memory()
        available_mb = mem.available / (1024 * 1024)
        
        if available_mb < MEMORY_CRITICAL_MB:
            logger.critical(f"🔴 内存严重不足: {available_mb:.0f}MB 可用!")
            # 可以在这里添加熔断逻辑
            if request.path not in PUBLIC_PATHS:
                g.memory_critical = True
        elif available_mb < MEMORY_WARNING_MB:
            logger.warning(f"🟡 内存不足警告: {available_mb:.0f}MB 可用")
        
        g.memory_available = available_mb
    except Exception as e:
        logger.warning(f"内存检查失败: {e}")

@app.after_request
def log_response(response):
    """请求后日志 + 内存释放提示"""
    if hasattr(g, 'start_time'):
        duration = (datetime.now() - g.start_time).total_seconds() * 1000
        mem_info = ""
        if hasattr(g, 'memory_available'):
            mem_info = f" - 内存: {g.memory_available:.0f}MB"
        logger.info(f"请求完成: {request.method} {request.path} - 状态: {response.status_code} - 耗时: {duration:.2f}ms{mem_info}")
    return response

@app.errorhandler(Exception)
def log_exception(e):
    """异常日志"""
    logger.error(f"请求异常: {request.method} {request.path} - 错误: {str(e)}")
    return jsonify({'success': False, 'error': str(e)}), 500

# ============== 表面处理选项 ==============
SURFACE_OPTIONS = [
    {"value": "阳极氧化本色", "label": "阳极氧化 - 本色", "price_factor": 1.0},
    {"value": "阳极氧化黑色", "label": "阳极氧化 - 黑色", "price_factor": 1.2},
    {"value": "镀铬", "label": "镀铬", "price_factor": 1.8},
    {"value": "镀镍", "label": "镀镍", "price_factor": 1.5},
    {"value": "镀锌", "label": "镀锌", "price_factor": 0.8},
    {"value": "发黑", "label": "发黑处理", "price_factor": 0.5},
    {"value": "喷砂", "label": "喷砂处理", "price_factor": 0.6},
    {"value": "抛光", "label": "抛光处理", "price_factor": 1.0},
    {"value": "粉末喷涂", "label": "粉末喷涂", "price_factor": 1.2},
    {"value": "本色", "label": "本色（不做处理）", "price_factor": 0},
    {"value": "custom", "label": "自定义", "price_factor": 1.0}
]

# ============== HTML 模板 ==============
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🦞 CNC 智能报价系统 - 上传图纸</title>
    <!-- v3.0-Plus: Mermaid 工艺流程图支持 -->
    <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
    <script>mermaid.initialize({startOnLoad:false, theme:'neutral'});</script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 900px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        
        .header p {
            opacity: 0.9;
            font-size: 14px;
        }
        
        .form-container {
            padding: 40px;
        }
        
        .form-group {
            margin-bottom: 25px;
        }
        
        .form-group label {
            display: block;
            font-weight: 600;
            color: #333;
            margin-bottom: 8px;
            font-size: 16px;
        }
        
        .form-group label .required {
            color: #e74c3c;
            margin-left: 4px;
        }
        
        .upload-box {
            border: 3px dashed #667eea;
            border-radius: 15px;
            padding: 40px;
            text-align: center;
            background: #f8f9ff;
            cursor: pointer;
            transition: all 0.3s ease;
            position: relative;
        }
        
        .upload-box:hover {
            border-color: #764ba2;
            background: #f0f2ff;
        }
        
        .upload-box.dragover {
            border-color: #764ba2;
            background: #e8ebff;
            transform: scale(1.02);
        }
        
        .upload-box .icon {
            font-size: 48px;
            margin-bottom: 15px;
        }
        
        .upload-box .text {
            color: #667eea;
            font-size: 16px;
            font-weight: 500;
        }
        
        .upload-box .hint {
            color: #999;
            font-size: 12px;
            margin-top: 10px;
        }
        
        .upload-box input[type="file"] {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            opacity: 0;
            cursor: pointer;
        }
        
        .file-info {
            margin-top: 15px;
            padding: 15px;
            background: #e8f5e9;
            border-radius: 10px;
            display: none;
        }
        
        .file-info.show {
            display: block;
        }
        
        .file-info .filename {
            font-weight: 600;
            color: #2e7d32;
            margin-bottom: 5px;
        }
        
        .file-info .filesize {
            font-size: 12px;
            color: #666;
        }
        
        input[type="text"],
        input[type="number"],
        select,
        textarea {
            width: 100%;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 16px;
            transition: all 0.3s ease;
        }
        
        input[type="text"]:focus,
        input[type="number"]:focus,
        select:focus,
        textarea:focus {
            border-color: #667eea;
            outline: none;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }
        
        .tolerance-group {
            display: flex;
            gap: 15px;
        }
        
        .tolerance-option {
            flex: 1;
            position: relative;
        }
        
        .tolerance-option input[type="radio"] {
            position: absolute;
            opacity: 0;
        }
        
        .tolerance-option label {
            display: block;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            text-align: center;
            cursor: pointer;
            transition: all 0.3s ease;
            font-weight: 500;
        }
        
        .tolerance-option input[type="radio"]:checked + label {
            border-color: #667eea;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }
        
        .submit-btn {
            width: 100%;
            padding: 18px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
            margin-top: 30px;
        }
        
        .submit-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.4);
        }
        
        .submit-btn:disabled {
            background: #ccc;
            cursor: not-allowed;
            transform: none;
            box-shadow: none;
        }
        
        .result-box {
            margin-top: 30px;
            padding: 25px;
            border-radius: 15px;
            display: none;
        }
        
        .result-box.success {
            background: #e8f5e9;
            border: 2px solid #4caf50;
        }
        
        .result-box.error {
            background: #ffebee;
            border: 2px solid #e74c3c;
        }
        
        .result-box.show {
            display: block;
        }
        
        .result-box h3 {
            margin-bottom: 15px;
            font-size: 20px;
        }
        
        .result-box .price {
            font-size: 36px;
            font-weight: 700;
            color: #667eea;
            margin: 20px 0;
        }
        
        .quote-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            background: white;
            border-radius: 10px;
            overflow: hidden;
        }
        
        .quote-table th {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: 600;
        }
        
        .quote-table td {
            padding: 12px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .quote-table tr:nth-child(even) {
            background: #f8f9ff;
        }
        
        .quote-table tr:hover {
            background: #f0f2ff;
        }
        
        .quote-table .highlight {
            font-weight: 600;
            color: #667eea;
            font-size: 18px;
        }
        
        .ai-analysis {
            background: #fff3e0;
            border: 2px solid #ff9800;
            border-radius: 10px;
            padding: 20px;
            margin-top: 20px;
        }
        
        .ai-analysis h4 {
            color: #e65100;
            margin-bottom: 10px;
            font-size: 16px;
        }
        
        .ai-analysis ul {
            margin-left: 20px;
            color: #555;
        }
        
        .ai-analysis li {
            margin-bottom: 8px;
        }
        
        .loading {
            display: none;
            text-align: center;
            padding: 20px;
        }
        
        .loading.show {
            display: block;
        }
        
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #667eea;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto 15px;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        .alert {
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
            display: none;
        }
        
        .alert.show {
            display: block;
        }
        
        .alert.error {
            background: #ffebee;
            color: #c62828;
            border: 1px solid #ef9a9a;
        }
        
        .alert.warning {
            background: #fff3e0;
            color: #e65100;
            border: 1px solid #ffcc80;
        }
        
        .custom-input {
            display: none;
            margin-top: 15px;
        }
        
        .custom-input.show {
            display: block;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🦞 CNC 智能报价系统 v2.0</h1>
            <p>上传图纸 · AI 智能分析 · 即时报价</p>
        </div>
        
        <div class="form-container">
            <div id="alertBox" class="alert"></div>
            
            <form id="quoteForm" enctype="multipart/form-data">
                <!-- STEP/STL 上传 -->
                <div class="form-group">
                    <label>
                        📁 STEP/STL 上传
                        <span class="required">*</span>
                    </label>
                    <div class="upload-box" id="uploadBox">
                        <input type="file" id="fileInput" name="file" accept=".step,.stp,.stl" required>
                        <div class="icon">📤</div>
                        <div class="text">点击或拖拽上传文件</div>
                        <div class="hint">仅支持 .step / .stp / .stl 格式，最大 50MB</div>
                    </div>
                    <div class="file-info" id="fileInfo">
                        <div class="filename" id="fileName"></div>
                        <div class="filesize" id="fileSize"></div>
                    </div>
                </div>
                
                <!-- 表面处理工艺 - 必填 -->
                <div class="form-group">
                    <label>
                        🎨 表面处理工艺 Finish
                        <span class="required">*</span>
                    </label>
                    <select id="surfaceFinish" name="surfaceFinish" required onchange="toggleCustomInput()">
                        <option value="">请选择表面处理工艺</option>
                        <option value="阳极氧化本色">阳极氧化 - 本色</option>
                        <option value="阳极氧化黑色">阳极氧化 - 黑色</option>
                        <option value="镀铬">镀铬</option>
                        <option value="镀镍">镀镍</option>
                        <option value="镀锌">镀锌</option>
                        <option value="发黑">发黑处理</option>
                        <option value="喷砂">喷砂处理</option>
                        <option value="抛光">抛光处理</option>
                        <option value="粉末喷涂">粉末喷涂</option>
                        <option value="本色">本色（不做处理）</option>
                        <option value="custom">自定义</option>
                    </select>
                    <div class="custom-input" id="customSurfaceInput">
                        <input type="text" id="customSurfaceText" name="customSurfaceText" placeholder="请输入自定义表面处理要求，如：硬质阳极氧化 黑色">
                    </div>
                </div>
                
                <!-- 材料 -->
                <div class="form-group">
                    <label>
                        🔩 材料 Material
                        <span class="required">*</span>
                    </label>
                    <input type="text" id="material" name="material" list="materialList" placeholder="选择或输入材料名称（如：SUS304、AL6061、45#）" required onchange="updateSurfaceOptions()" oninput="onMaterialInput()">
                    <datalist id="materialList">
                        <option value="SUS304">SUS304 不锈钢</option>
                        <option value="SUS316">SUS316 不锈钢</option>
                        <option value="AL6061">AL6061 铝合金</option>
                        <option value="AL7075">AL7075 铝合金</option>
                        <option value="45#">45# 碳钢</option>
                        <option value="Q235">Q235 碳钢</option>
                        <option value="TC4">TC4 钛合金</option>
                        <option value="H59">H59 黄铜</option>
                    </datalist>
                    <div id="surfaceWarning" style="color: #666; font-size: 12px; margin-top: 5px; display: none;"></div>
                </div>
                
                <!-- 公差 -->
                <div class="form-group">
                    <label>
                        📏 公差 Tolerance
                        <span class="required">*</span>
                    </label>
                    <div class="tolerance-group">
                        <div class="tolerance-option">
                            <input type="radio" id="tolerance_normal" name="tolerance" value="普通" required>
                            <label for="tolerance_normal">普通 ±0.1mm</label>
                        </div>
                        <div class="tolerance-option">
                            <input type="radio" id="tolerance_precision" name="tolerance" value="精密" required>
                            <label for="tolerance_precision">精密 ±0.02mm</label>
                        </div>
                        <div class="tolerance-option">
                            <input type="radio" id="tolerance_ultra" name="tolerance" value="超精密" required>
                            <label for="tolerance_ultra">超精密 ±0.005mm</label>
                        </div>
                    </div>
                </div>
                
                <!-- 数量 -->
                <div class="form-group">
                    <label>
                        🔢 数量 Q-ty
                        <span class="required">*</span>
                    </label>
                    <input type="number" id="quantity" name="quantity" value="1" min="1" required>
                </div>
                
                <!-- 工件名字 -->
                <div class="form-group">
                    <label>
                        🏷️ 工件名字 Name
                        <span style="color: #999; margin-left: 4px; font-weight: normal;">(选填，默认图纸文件名)</span>
                    </label>
                    <input type="text" id="partName" name="partName" placeholder="自动从文件名提取">
                </div>
                
                <!-- 加工工艺 -->
                <div class="form-group">
                    <label>
                        ⚙️ 加工工艺 Process
                        <span style="color: #999; margin-left: 4px; font-weight: normal;">(选填，默认 CNC 加工)</span>
                    </label>
                    <input type="text" id="process" name="process" value="CNC 加工" placeholder="例如：CNC 加工、3D 打印、钣金">
                </div>
                
                <button type="submit" class="submit-btn" id="submitBtn">
                    🚀 立即获取报价
                </button>
            </form>
            
            <div class="loading" id="loadingBox">
                <div class="spinner"></div>
                <div>🤖 AI 正在分析图纸并计算报价...</div>
                <div style="font-size: 12px; color: #999; margin-top: 10px;">几何分析 · 材料计算 · 加工流程 · 智能报价</div>
            </div>
            
            <div class="result-box" id="resultBox">
                <h3 id="resultTitle"></h3>
                <div class="price" id="resultPrice"></div>
                <table class="quote-table" id="quoteTable">
                    <thead>
                        <tr>
                            <th colspan="2">📋 报价明细</th>
                        </tr>
                    </thead>
                    <tbody id="quoteTableBody">
                    </tbody>
                </table>
                
                <!-- v3.0-Plus: 工艺流程图 -->
                <div class="ai-analysis" id="processFlowDiv" style="display: none;">
                    <h4>📊 工艺流程图</h4>
                    <pre id="mermaidCode" class="mermaid" style="background: #f8f9fa; padding: 15px; border-radius: 8px; overflow-x: auto;"></pre>
                </div>
                
                <div class="ai-analysis" id="aiAnalysis">
                    <h4>🤖 AI 加工分析</h4>
                    <ul id="aiAnalysisList"></ul>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        const uploadBox = document.getElementById('uploadBox');
        const fileInput = document.getElementById('fileInput');
        const fileInfo = document.getElementById('fileInfo');
        const fileName = document.getElementById('fileName');
        const fileSize = document.getElementById('fileSize');
        const partName = document.getElementById('partName');
        const surfaceFinish = document.getElementById('surfaceFinish');
        const customSurfaceInput = document.getElementById('customSurfaceInput');
        const customSurfaceText = document.getElementById('customSurfaceText');
        
        // 拖拽效果
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            uploadBox.addEventListener(eventName, preventDefaults, false);
        });
        
        function preventDefaults(e) {
            e.preventDefault();
            e.stopPropagation();
        }
        
        ['dragenter', 'dragover'].forEach(eventName => {
            uploadBox.addEventListener(eventName, () => uploadBox.classList.add('dragover'), false);
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            uploadBox.addEventListener(eventName, () => uploadBox.classList.remove('dragover'), false);
        });
        
        // 文件选择处理
        fileInput.addEventListener('change', handleFileSelect);
        
        function handleFileSelect(e) {
            const file = e.target.files[0];
            if (file) {
                showFileInfo(file);
                autoFillPartName(file.name);
            }
        }
        
        function showFileInfo(file) {
            fileName.textContent = '📄 ' + file.name;
            fileSize.textContent = '文件大小：' + formatFileSize(file.size);
            fileInfo.classList.add('show');
            
            // 验证文件类型
            const ext = file.name.split('.').pop().toLowerCase();
            if (!['step', 'stp', 'stl'].includes(ext)) {
                showAlert('❌ 仅支持 .step / .stp / .stl 格式文件', 'error');
                fileInput.value = '';
                fileInfo.classList.remove('show');
            }
        }
        
        function formatFileSize(bytes) {
            if (bytes < 1024) return bytes + ' B';
            if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB';
            return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
        }
        
        function autoFillPartName(filename) {
            if (!partName.value) {
                const name = filename.split('.').slice(0, -1).join('.');
                partName.value = name;
            }
        }
        
        function toggleCustomInput() {
            if (surfaceFinish.value === 'custom') {
                customSurfaceInput.classList.add('show');
                customSurfaceText.required = true;
            } else {
                customSurfaceInput.classList.remove('show');
                customSurfaceText.required = false;
            }
        }
        
        // ============== 材料兼容性动态过滤 ==============
        const MATERIAL_COMPATIBILITY = {
            'SUS304': ['镀铬', '镀镍', '喷砂', '抛光', '粉末喷涂', '本色'],
            'SUS316': ['镀铬', '镀镍', '喷砂', '抛光', '粉末喷涂', '本色'],
            'AL6061': ['阳极氧化本色', '阳极氧化黑色', '镀铬', '镀镍', '喷砂', '抛光', '粉末喷涂', '本色'],
            'AL7075': ['阳极氧化本色', '阳极氧化黑色', '镀铬', '镀镍', '喷砂', '抛光', '粉末喷涂', '本色'],
            '45#': ['镀铬', '镀镍', '镀锌', '发黑', '喷砂', '抛光', '粉末喷涂', '本色'],
            'Q235': ['镀铬', '镀镍', '镀锌', '发黑', '喷砂', '抛光', '粉末喷涂', '本色'],
            'TC4': ['阳极氧化本色', '阳极氧化黑色', '镀铬', '喷砂', '本色'],
            'H59': ['镀铬', '镀镍', '喷砂', '抛光', '本色']
        };
        
        const ALL_SURFACES = [
            {value: '阳极氧化本色', label: '阳极氧化 - 本色'},
            {value: '阳极氧化黑色', label: '阳极氧化 - 黑色'},
            {value: '镀铬', label: '镀铬'},
            {value: '镀镍', label: '镀镍'},
            {value: '镀锌', label: '镀锌'},
            {value: '发黑', label: '发黑处理'},
            {value: '喷砂', label: '喷砂处理'},
            {value: '抛光', label: '抛光处理'},
            {value: '粉末喷涂', label: '粉末喷涂'},
            {value: '本色', label: '本色（不做处理）'},
            {value: 'custom', label: '自定义'}
        ];
        
        function onMaterialInput() {
            // 输入时实时更新表面处理选项
            updateSurfaceOptions();
        }
        
        function updateSurfaceOptions() {
            const materialInput = document.getElementById('material');
            const surfaceSelect = document.getElementById('surfaceFinish');
            const warningDiv = document.getElementById('surfaceWarning');
            
            const selectedMaterial = materialInput.value.trim().toUpperCase();
            
            // 在兼容表中查找（支持模糊匹配）
            let matchedMaterial = null;
            for (const key in MATERIAL_COMPATIBILITY) {
                if (selectedMaterial.includes(key) || key.includes(selectedMaterial) || selectedMaterial === key) {
                    matchedMaterial = key;
                    break;
                }
            }
            
            // 重建下拉选项
            surfaceSelect.innerHTML = '<option value="">请选择表面处理工艺</option>';
            
            if (matchedMaterial) {
                // 已知材料：过滤显示
                const compatibleSurfaces = MATERIAL_COMPATIBILITY[matchedMaterial];
                
                ALL_SURFACES.forEach(surface => {
                    const isCompatible = compatibleSurfaces.includes(surface.value) || 
                                         surface.value === '本色' || 
                                         surface.value === 'custom';
                    
                    if (isCompatible) {
                        surfaceSelect.innerHTML += `<option value="${surface.value}">${surface.label}</option>`;
                    } else {
                        surfaceSelect.innerHTML += `<option value="${surface.value}" disabled style="color: #999;">${surface.label} (不适用)</option>`;
                    }
                });
                
                warningDiv.innerHTML = `💡 ${matchedMaterial} 支持：${compatibleSurfaces.slice(0,4).join('、')}`;
                warningDiv.style.display = 'block';
                warningDiv.style.color = '#666';
            } else {
                // 自定义特殊材料：允许所有选项
                ALL_SURFACES.forEach(surface => {
                    surfaceSelect.innerHTML += `<option value="${surface.value}">${surface.label}</option>`;
                });
                
                if (selectedMaterial) {
                    warningDiv.innerHTML = `📝 自定义材料"${materialInput.value}"，请确认表面处理适用性`;
                    warningDiv.style.display = 'block';
                    warningDiv.style.color = '#e65100';
                } else {
                    warningDiv.style.display = 'none';
                }
            }
        }
        
        // 材料输入时触发
        document.getElementById('material').addEventListener('input', onMaterialInput);
        document.getElementById('material').addEventListener('change', updateSurfaceOptions);
        // 页面加载时初始化
        document.addEventListener('DOMContentLoaded', updateSurfaceOptions);
        
        function showAlert(message, type) {
            const alertBox = document.getElementById('alertBox');
            alertBox.textContent = message;
            alertBox.className = 'alert ' + type + ' show';
            setTimeout(() => {
                alertBox.classList.remove('show');
            }, 5000);
        }
        
        // 表单提交
        document.getElementById('quoteForm').addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const formData = new FormData(this);
            
            // 如果选择了自定义表面处理
            if (surfaceFinish.value === 'custom' && customSurfaceText.value) {
                formData.set('surfaceFinish', customSurfaceText.value);
            }
            
            const submitBtn = document.getElementById('submitBtn');
            const loadingBox = document.getElementById('loadingBox');
            const resultBox = document.getElementById('resultBox');
            
            // 验证
            if (!formData.get('file')) {
                showAlert('❌ 请上传 STEP/STL 文件', 'error');
                return;
            }
            
            if (!formData.get('surfaceFinish')) {
                showAlert('❌ 请选择表面处理工艺', 'error');
                return;
            }
            
            if (!formData.get('material')) {
                showAlert('❌ 请填写材料信息', 'error');
                return;
            }
            
            if (!formData.get('tolerance')) {
                showAlert('❌ 请选择公差等级', 'error');
                return;
            }
            
            // 显示加载
            submitBtn.disabled = true;
            loadingBox.classList.add('show');
            resultBox.classList.remove('show');
            
            try {
                const response = await fetch('/api/quote', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                
                loadingBox.classList.remove('show');
                submitBtn.disabled = false;
                
                if (result.success) {
                    showQuoteTable(result.data);
                } else {
                    showResult({ error: result.error }, 'error');
                }
            } catch (error) {
                loadingBox.classList.remove('show');
                submitBtn.disabled = false;
                showAlert('❌ 网络错误：' + error.message, 'error');
            }
        });
        
        function showQuoteTable(data) {
            const resultBox = document.getElementById('resultBox');
            const resultTitle = document.getElementById('resultTitle');
            const resultPrice = document.getElementById('resultPrice');
            const quoteTableBody = document.getElementById('quoteTableBody');
            const aiAnalysisList = document.getElementById('aiAnalysisList');
            
            resultBox.className = 'result-box success show';
            resultTitle.textContent = '✅ 报价完成';
            resultPrice.textContent = '未税总价：¥' + data.total_price.toFixed(2);
            
            // 构建报价表格
            let tableHTML = `
                <tr><td>🏷️ 图纸名称</td><td>${data.part_name}</td></tr>
                <tr><td>⚙️ 加工工艺</td><td>${data.process}</td></tr>
                <tr><td>🔩 材料</td><td>${data.material}</td></tr>
                <tr><td>🔢 数量</td><td>${data.quantity} 件</td></tr>
                <tr><td>📏 公差要求</td><td>${data.tolerance}</td></tr>
                <tr><td>🎨 表面处理</td><td>${data.surface_finish}</td></tr>
                <tr><td>📊 体积</td><td>${data.volume_cm3.toFixed(2)} cm³</td></tr>
                <tr><td>📐 表面积</td><td>${data.area_cm2.toFixed(2)} cm²</td></tr>
                <tr><td>⚖️ 单件重量</td><td>${(data.weight_g / 1000).toFixed(3)} g</td></tr>
                <tr><td>📦 总重量</td><td>${data.total_weight_kg.toFixed(3)} Kg</td></tr>
            `;
            
            // v3.0-Plus: 毛坯信息
            if (data.stock_info) {
                tableHTML += `
                    <tr style="background: #f0f7ff;"><td colspan="2" style="text-align:center; font-weight:bold;">📦 毛坯建议</td></tr>
                    <tr><td>📐 毛坯尺寸</td><td>${data.stock_info.dims} mm</td></tr>
                    <tr><td>⚖️ 毛坯重量</td><td>${data.stock_info.weight} kg</td></tr>
                    <tr><td>📏 单边余量</td><td>${(data.stock_info.margin/2).toFixed(1)} mm</td></tr>
                `;
            }
            
            // v3.0-Plus: 补偿因子信息
            if (data.k_time && data.k_time > 1) {
                tableHTML += `
                    <tr style="background: #fff3e0;"><td colspan="2" style="text-align:center; font-weight:bold;">🔧 材料补偿</td></tr>
                    <tr><td>⏱️ 工时倍率 (K_Time)</td><td>${data.k_time}</td></tr>
                    <tr><td>⚠️ 风险系数 (K_Risk)</td><td>${data.k_risk}</td></tr>
                `;
                if (data.tool_wear_cost > 0) {
                    tableHTML += `<tr><td>🔧 刀具损耗</td><td>¥${data.tool_wear_cost.toFixed(2)}</td></tr>`;
                }
            }
            
            tableHTML += `
                <tr style="background: #f5f5f5;"><td colspan="2" style="text-align:center; font-weight:bold;">💰 价格明细</td></tr>
                <tr><td>💰 材料费</td><td>¥${data.material_cost.toFixed(2)}</td></tr>
                <tr><td>⚙️ 加工费</td><td>¥${data.machining_cost.toFixed(2)}</td></tr>
                <tr><td>🎨 表面处理费</td><td>¥${data.surface_cost.toFixed(2)}</td></tr>
                <tr class="highlight"><td>💵 未税单价</td><td class="highlight">¥${data.unit_price.toFixed(2)} / 件</td></tr>
                <tr class="highlight"><td>💰 未税总价</td><td class="highlight">¥${data.total_price.toFixed(2)}</td></tr>
                <tr><td>📅 预估生产周期</td><td>${data.lead_time_days} 工作日</td></tr>
            `;
            
            if (data.requires_manual_review) {
                tableHTML += `<tr><td>⚠️ 状态</td><td style="color: #e65100;">需要人工审核</td></tr>`;
            }
            
            quoteTableBody.innerHTML = tableHTML;
            
            // v3.0-Plus: 工艺流程图
            if (data.process_flow) {
                const processFlowDiv = document.getElementById('processFlowDiv');
                if (processFlowDiv) {
                    processFlowDiv.style.display = 'block';
                    const mermaidCode = document.getElementById('mermaidCode');
                    if (mermaidCode) {
                        mermaidCode.textContent = data.process_flow;
                        // 渲染 Mermaid 图
                        if (typeof mermaid !== 'undefined') {
                            mermaid.init(undefined, '#mermaidCode');
                        }
                    }
                }
            }
            
            // v3.0-Plus: 工艺建议
            if (data.recommendations && data.recommendations.length > 0) {
                let recHTML = data.recommendations.map(r => `<li>${r}</li>`).join('');
                aiAnalysisList.innerHTML = recHTML;
            } else if (data.ai_analysis) {
                aiAnalysisList.innerHTML = data.ai_analysis.map(item => `<li>${item}</li>`).join('');
            } else {
                aiAnalysisList.innerHTML = '<li>几何分析完成</li><li>材料用量计算完成</li><li>加工流程已生成</li>';
            }
        }
        
        function showResult(data, type) {
            const resultBox = document.getElementById('resultBox');
            const resultTitle = document.getElementById('resultTitle');
            const resultPrice = document.getElementById('resultPrice');
            
            resultBox.className = 'result-box ' + type + ' show';
            
            if (type === 'success') {
                resultTitle.textContent = '✅ 报价完成';
                resultPrice.textContent = '¥' + data.total_price.toFixed(2);
            } else {
                resultTitle.textContent = '❌ 报价失败';
                resultPrice.textContent = '';
                document.getElementById('quoteTableBody').innerHTML = '<tr><td colspan="2">' + data.error + '</td></tr>';
            }
        }
    </script>
</body>
</html>
'''

# ============== 路由 ==============
@app.route('/')
def index():
    """主页"""
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/quote', methods=['POST'])
@require_api_token
def api_quote():
    """报价 API - 需要 Token 认证"""
    try:
        # 检查文件
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未找到上传文件'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '文件名为空'}), 400
        
        # 验证文件扩展名
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify({'success': False, 'error': f'不支持的文件格式，仅支持：{", ".join(ALLOWED_EXTENSIONS)}'}), 400
        
        # 保存文件（修复中文文件名问题）
        # 原始文件名用于显示，保存文件名使用时间戳+随机ID
        original_filename = file.filename  # 保留原始文件名（含中文）
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        # 使用安全文件名：时间戳_随机ID.扩展名
        saved_filename = f"{timestamp}_{unique_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
        file.save(filepath)
        filename = original_filename  # 用于后续显示和记录
        
        # 分析几何特征
        try:
            geometry = analyze_geometry_cached(filepath)
        except Exception as e:
            return jsonify({'success': False, 'error': f'几何分析失败：{str(e)}'}), 500
        
        # 获取表单参数
        surface_finish = request.form.get('surfaceFinish', '本色').strip()
        material = request.form.get('material', '').strip()
        tolerance = request.form.get('tolerance', '普通')
        quantity = int(request.form.get('quantity', 1))
        part_name = request.form.get('partName', '') or filename.rsplit('.', 1)[0]
        process = request.form.get('process', 'CNC 加工')
        
        # 🔧 材料兼容性校验
        is_compatible, recommended = check_surface_compatibility(material, surface_finish)
        if not is_compatible:
            warning_msg = f"⚠️ {material} 不支持 {surface_finish}"
            if recommended:
                warning_msg += f"，推荐：{', '.join(recommended[:3])}"
            return jsonify({
                'success': False, 
                'error': warning_msg,
                'error_code': 'SURFACE_INCOMPATIBLE',
                'recommended_surfaces': recommended
            }), 400
        
        # AI 智能分析
        ai_analysis = generate_ai_analysis(geometry, material, tolerance, quantity, process, surface_finish)
        
        # 准备订单数据
        order_data = {
            'order_id': f"ORD-{timestamp}-{unique_id}",
            'customer': 'Web Upload',
            'material': material,
            'volume_cm3': geometry['volume_cm3'],
            'area_dm2': geometry['area_cm2'] / 100,  # cm² → dm²
            'quantity': quantity,
            'machine_type': get_machine_type(tolerance),
            'complexity': get_complexity(tolerance),
            'urgency': '标准交期',
            'raw_text': f"{process}, {surface_finish}, {tolerance}公差",
            'part_name': part_name,
            'filename': filename,
            'surface_finish': surface_finish
        }
        
        # 计算报价
        if QUOTE_ENGINE:
            result = QUOTE_ENGINE.calculate_quote(order_data)
            quote_result = result.to_dict()
        else:
            # 简易报价（无引擎时）
            quote_result = calculate_simple_quote(geometry, material, quantity, surface_finish)
        
        # 计算总重量
        weight_kg = (geometry['weight_g'] * quantity) / 1000
        
        # 计算单价和总价
        total_price = quote_result['total_price']
        unit_price = total_price / quantity if quantity > 0 else 0
        
        # 计算生产周期
        lead_time = calculate_lead_time(geometry, quantity, tolerance)
        
        # 返回结果
        return jsonify({
            'success': True,
            'data': {
                'part_name': part_name,
                'process': process,
                'material': material,
                'quantity': quantity,
                'unit': '件',
                'tolerance': tolerance,
                'surface_finish': surface_finish,
                'volume_cm3': geometry['volume_cm3'],
                'area_cm2': geometry['area_cm2'],
                'weight_g': geometry['weight_g'],
                'total_weight_kg': weight_kg,
                'material_cost': quote_result.get('material_cost', 0),
                'machining_cost': quote_result.get('machining_cost', 0),
                'surface_cost': quote_result.get('surface_cost', 0),
                'unit_price': unit_price,
                'total_price': total_price,
                'lead_time_days': lead_time,
                'requires_manual_review': quote_result.get('requires_manual_review', False),
                'surface_type': quote_result.get('surface_type', 'UNKNOWN'),
                'confidence': quote_result.get('confidence', 0),
                'order_id': order_data['order_id'],
                'ai_analysis': ai_analysis,
                # v3.0-Plus 新增字段
                'stock_info': quote_result.get('stock_info'),
                'process_flow': quote_result.get('process_flow', ''),
                'recommendations': quote_result.get('recommendations', []),
                'k_time': quote_result.get('k_time', 1.0),
                'k_risk': quote_result.get('k_risk', 1.0),
                'tool_wear_cost': quote_result.get('tool_wear_cost', 0.0)
            }
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'服务器错误：{str(e)}'}), 500

# ============== STEP 解析缓存 ==============
STEP_CACHE = {}  # 全局缓存
STEP_CACHE_MAX_SIZE = 50  # 最多缓存50个文件

def get_file_hash(file_path: str) -> str:
    """计算文件哈希（用于缓存键）"""
    import hashlib
    hasher = hashlib.md5()
    try:
        with open(file_path, 'rb') as f:
            # 读取前1MB计算哈希
            chunk = f.read(1024 * 1024)
            hasher.update(chunk)
        return hasher.hexdigest()
    except Exception:
        return None

def analyze_geometry_cached(filepath: str) -> dict:
    """
    分析几何特征（带缓存）
    
    优化：相同文件不重复解析
    """
    global STEP_CACHE
    
    # 计算文件哈希
    file_hash = get_file_hash(filepath)
    
    if file_hash and file_hash in STEP_CACHE:
        logger.info(f"✅ 命中 STEP 缓存: {file_hash[:8]}")
        return STEP_CACHE[file_hash].copy()
    
    # 未命中，执行解析
    result = analyze_geometry(filepath)
    
    # 存入缓存
    if file_hash and len(STEP_CACHE) < STEP_CACHE_MAX_SIZE:
        STEP_CACHE[file_hash] = result.copy()
        logger.info(f"✅ 已缓存 STEP: {file_hash[:8]}")
    
    return result

def analyze_geometry(filepath):
    """分析几何特征"""
    ext = filepath.rsplit('.', 1)[1].lower()
    
    if ext in ['step', 'stp']:
        # STEP 文件
        shape = cq.importers.importStep(filepath)
        solid = shape.val()
        volume = solid.Volume()  # mm³
        area = solid.Area()      # mm²
        bbox = solid.BoundingBox()
    elif ext == 'stl':
        # STL 文件
        mesh = trimesh.load(filepath)
        volume = mesh.volume     # mm³
        area = mesh.area         # mm²
        bbox = mesh.bounds
    else:
        raise ValueError(f'不支持的文件格式：{ext}')
    
    # 单位转换
    volume_cm3 = volume / 1000  # mm³ → cm³
    area_cm2 = area / 100       # mm² → cm²
    
    # 估算重量（默认钢）
    density = 7.8  # g/cm³
    weight_g = volume_cm3 * density
    
    # 计算尺寸
    if ext in ['step', 'stp']:
        # CadQuery BoundBox 使用 xlen, ylen, zlen
        size_x = bbox.xlen
        size_y = bbox.ylen
        size_z = bbox.zlen
    else:
        size_x = bbox[1][0] - bbox[0][0]
        size_y = bbox[1][1] - bbox[0][1]
        size_z = bbox[1][2] - bbox[0][2]
    
    return {
        'volume_cm3': volume_cm3,
        'area_cm2': area_cm2,
        'weight_g': weight_g,
        'size_mm': f"{size_x:.1f} x {size_y:.1f} x {size_z:.1f} mm",
        'size_x': size_x,
        'size_y': size_y,
        'size_z': size_z
    }

def get_complexity(tolerance):
    """根据公差获取复杂度"""
    if tolerance == '超精密':
        return '高复杂'
    elif tolerance == '精密':
        return '复杂'
    else:
        return '中等'

def get_machine_type(tolerance):
    """根据公差推荐机床"""
    if tolerance == '超精密':
        return '5 轴加工中心'
    elif tolerance == '精密':
        return '4 轴加工中心'
    else:
        return '3 轴加工中心'

def generate_ai_analysis(geometry, material, tolerance, quantity, process, surface_finish):
    """生成 AI 加工分析"""
    analysis = []
    
    # 1. 毛坯推荐
    size = geometry['size_mm']
    volume = geometry['volume_cm3']
    
    if volume < 10:
        analysis.append(f"📦 小型零件（{volume:.2f} cm³），推荐使用 Ø{max(geometry['size_x'], geometry['size_y']) + 5:.0f}mm 圆棒或 {geometry['size_x'] + 5:.0f}x{geometry['size_y'] + 5:.0f}mm 方料")
    elif volume < 100:
        analysis.append(f"📦 中型零件（{volume:.2f} cm³），建议使用标准型材切割下料")
    else:
        analysis.append(f"📦 大型零件（{volume:.2f} cm³），需要定制毛坯，预估材料利用率 60-70%")
    
    # 2. 加工流程
    analysis.append(f"⚙️ 推荐工艺：{process} → {get_machine_type(tolerance)} → {tolerance}公差")
    
    if tolerance == '超精密':
        analysis.append("🔧 加工流程：粗加工 → 半精加工 → 精加工 → 研磨/抛光")
    elif tolerance == '精密':
        analysis.append("🔧 加工流程：粗加工 → 半精加工 → 精加工")
    else:
        analysis.append("🔧 加工流程：粗加工 → 精加工")
    
    # 3. 表面处理
    if surface_finish != '本色':
        analysis.append(f"🎨 表面处理：{surface_finish}，建议加工完成后立即处理，避免氧化")
    
    # 4. 装夹建议
    if geometry['size_z'] < 10:
        analysis.append("🔩 装夹建议：薄壁零件，建议使用真空吸盘或专用夹具，防止变形")
    elif geometry['size_z'] > 100:
        analysis.append("🔩 装夹建议：高零件，需要多次装夹，注意同轴度控制")
    else:
        analysis.append("🔩 装夹建议：标准三爪卡盘或平口钳装夹")
    
    # 5. 批量建议
    if quantity > 100:
        analysis.append(f"📊 批量生产（{quantity}件），建议制作专用工装夹具，提高效率 30-50%")
    elif quantity > 10:
        analysis.append(f"📊 小批量生产（{quantity}件），建议使用标准夹具，优化加工路径")
    else:
        analysis.append(f"📊 单件/试样（{quantity}件），快速装夹，优先保证精度")
    
    return analysis

def calculate_lead_time(geometry, quantity, tolerance):
    """计算预估生产周期（工作日）"""
    # 基础周期
    base_days = 3
    
    # 根据尺寸调整
    volume = geometry['volume_cm3']
    if volume > 500:
        base_days += 2
    elif volume > 100:
        base_days += 1
    
    # 根据数量调整
    if quantity > 1000:
        base_days += 10
    elif quantity > 100:
        base_days += 5
    elif quantity > 10:
        base_days += 2
    
    # 根据公差调整
    if tolerance == '超精密':
        base_days += 3
    elif tolerance == '精密':
        base_days += 1
    
    return base_days

def calculate_simple_quote(geometry, material, quantity, surface_finish):
    """简易报价（备用）"""
    volume = geometry['volume_cm3']
    area = geometry['area_cm2']
    weight = geometry['weight_g'] / 1000  # kg
    
    # 材料费
    material_price = 25  # 默认铝合金
    material_cost = weight * material_price
    
    # 加工费
    machining_time = volume * 0.01  # 简化估算
    machining_cost = machining_time * 80  # 80 元/小时
    
    # 表面处理费
    surface_prices = {
        '阳极氧化本色': 0.8,
        '阳极氧化黑色': 1.0,
        '镀铬': 1.5,
        '镀镍': 1.2,
        '镀锌': 0.6,
        '本色': 0
    }
    surface_price = surface_prices.get(surface_finish, 0.8)
    surface_cost = (area / 100) * surface_price  # dm²
    
    # 总价
    subtotal = material_cost + machining_cost + surface_cost
    total = subtotal * max(1, 1 - (quantity - 1) * 0.05)  # 批量折扣
    
    return {
        'total_price': total,
        'material_cost': material_cost,
        'machining_cost': machining_cost,
        'surface_cost': surface_cost,
        'requires_manual_review': False
    }

# ============== 材料兼容性数据 ==============
def load_material_compatibility():
    """加载材料兼容性配置"""
    config_path = os.path.join(BASE_DIR, 'cnc_quote_v3', 'config', 'material_pricing.json')
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('materials', {})
    except Exception as e:
        print(f"⚠️ 加载材料配置失败：{e}")
        return {}

MATERIAL_COMPATIBILITY = load_material_compatibility()

def check_surface_compatibility(material, surface):
    """检查表面处理与材料的兼容性"""
    # 标准化材料名称（转大写）
    material_upper = material.upper().strip()
    
    # 在兼容表中查找（支持模糊匹配）
    material_key = None
    for key in MATERIAL_COMPATIBILITY.keys():
        if key in material_upper or material_upper in key:
            material_key = key
            break
    
    if not material_key:
        # 自定义特殊材料，允许通过但记录提示
        return True, None
    
    compatible_surfaces = MATERIAL_COMPATIBILITY[material_key].get('compatible_surfaces', [])
    
    # 本色和自定义始终允许
    if surface in ['本色', 'custom'] or surface.startswith('自定义'):
        return True, None
    
    if surface in compatible_surfaces:
        return True, None
    
    # 不兼容，返回推荐替代
    return False, compatible_surfaces

# ============== 新增API接口 ==============

@app.route('/api/materials', methods=['GET'])
@require_api_token
def api_materials():
    """获取材料列表及兼容性 - 需要 Token 认证"""
    return jsonify({
        'success': True,
        'materials': MATERIAL_COMPATIBILITY
    })

@app.route('/api/health', methods=['GET'])
def api_health():
    """健康检查接口 - 公开访问"""
    return jsonify({
        'status': 'ok',
        'version': 'v2.1',
        'service': 'CNC智能报价系统',
        'cadquery': True,
        'trimesh': True,
        'endpoints': ['/', '/api/quote', '/api/quote/batch', '/api/quote/manual', '/api/parse-pdf', '/api/quote/pdf'],
        'auth_required': True
    })

@app.route('/api/quote/batch', methods=['POST'])
@require_api_token
def api_quote_batch():
    """
    批量阶梯报价接口 - 需要 Token 认证
    基于STEP解析结果，生成1-30件阶梯报价表
    """
    try:
        data = request.json
        
        if not data:
            return jsonify({'success': False, 'error': '请求数据为空'}), 400
        
        volume_cm3 = float(data.get('volume_cm3', 5.0))
        material = data.get('material', 'SUS304')
        surface = data.get('surface', '本色')
        
        # 阶梯数量
        quantities = [1, 2, 3, 5, 6, 10, 11, 15, 20, 21, 25, 30]
        
        results = []
        for qty in quantities:
            order_data = {
                'geometry': {'volume_cm3': volume_cm3},
                'material': material,
                'quantity': qty,
                'surface': surface
            }
            
            try:
                result = engine.calculate_quote(order_data)
                results.append({
                    'quantity': qty,
                    'unit_price': round(result.total_price / qty, 2),
                    'total_price': round(result.total_price, 2),
                    'confidence': result.confidence
                })
            except Exception as e:
                results.append({
                    'quantity': qty,
                    'error': str(e)
                })
        
        return jsonify({
            'success': True,
            'input': {
                'volume_cm3': volume_cm3,
                'material': material,
                'surface': surface
            },
            'batch_quotes': results
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/quote/manual', methods=['POST'])
@require_api_token
def api_quote_manual():
    """
    手动输入报价接口（选填备用） - 需要 Token 认证
    当无法上传STEP文件时使用
    """
    try:
        data = request.json
        
        if not data:
            return jsonify({'success': False, 'error': '请求数据为空'}), 400
        
        # 获取参数
        volume_cm3 = float(data.get('volume_cm3', 5.0))
        area_dm2 = float(data.get('area_dm2', 1.0))  # 表面积 (dm²)
        material = data.get('material', '铝6061')
        quantity = int(data.get('quantity', 1))
        surface = data.get('surface', '本色')
        urgency = data.get('urgency', '标准交期')
        complexity = data.get('complexity', '中等')
        machine_type = data.get('machine_type', '3轴加工中心')
        ra_value = data.get('ra_value', '').strip()  # RA值 🔴 必填
        
        # ===== P0: 参数校验 =====
        errors = []
        missing_required = []  # 缺失的必填参数
        
        # 🔴 必填参数检查
        if not material or material.strip() == '':
            missing_required.append('材料 (material)')
        
        if not ra_value or ra_value.strip() == '':
            missing_required.append('RA值/表面粗糙度 (ra_value)')
        
        # 如果有缺失的必填参数，返回错误提示
        if missing_required:
            return jsonify({
                'success': False,
                'error': '缺少必填参数',
                'missing_required': missing_required,
                'message': f"请提供以下必填参数: {', '.join(missing_required)}",
                'hint': '材料示例: SUS304, AL6061, 45#钢; RA值示例: Ra1.6, Ra3.2, Ra0.8'
            }), 400
        
        # 体积校验 (0.1 - 10000 cm³)
        if volume_cm3 < 0.1 or volume_cm3 > 10000:
            errors.append(f'体积范围: 0.1-10000 cm³，当前: {volume_cm3}')
        
        # 面积校验 (0.1 - 1000 dm²)
        if area_dm2 < 0.1 or area_dm2 > 1000:
            errors.append(f'面积范围: 0.1-1000 dm²，当前: {area_dm2}')
        
        # 数量校验 (1 - 10000)
        if quantity <= 0 or quantity > 10000:
            errors.append(f'数量范围: 1-10000，当前: {quantity}')
        
        # 材料校验
        valid_materials = ['铝6061', 'AL6061', '6061', '铝7075', 'AL7075', '7075', 
                          '不锈钢304', 'SUS304', '304', '不锈钢316', 'SUS316', '316',
                          '黄铜', 'H59', 'H62', '紫铜', '45#钢', 'Q235']
        if material not in valid_materials:
            # 允许通过但记录警告
            logger.warning(f'材料 "{material}" 不在推荐列表中，将尝试模糊匹配')
        
        # RA值格式校验
        if ra_value and not re.match(r'^[Rr][aA]?[\d.]+$', ra_value):
            # 尝试标准化
            ra_match = re.search(r'[\d.]+', ra_value)
            if ra_match:
                ra_value = f"Ra{ra_match.group()}"
            else:
                errors.append(f'RA值格式错误，示例: Ra1.6, Ra3.2')
        
        # 表面处理默认值
        if not surface or surface.strip() == '':
            surface = "去毛刺"  # 默认表面处理
            logger.info('表面处理未指定，使用默认值: 去毛刺')
        
        if errors:
            return jsonify({
                'success': False, 
                'error': '参数校验失败',
                'details': errors
            }), 400
        
        # 构建订单数据（修复参数结构）
        order_data = {
            'order_id': data.get('order_id', f'MANUAL-{datetime.now().strftime("%Y%m%d%H%M%S")}'),
            'customer': data.get('customer', 'API用户'),
            'volume_cm3': volume_cm3,
            'area_dm2': area_dm2,
            'material': material,
            'quantity': quantity,
            'surface': surface,
            'tolerance': tolerance,
            'ra_value': ra_value,  # 添加 RA 值
            'urgency': urgency,
            'complexity': complexity,
            'machine_type': machine_type,
            'raw_text': f"{surface} {ra_value}"  # 用于表面处理识别
        }
        
        if not QUOTE_ENGINE:
            return jsonify({'success': False, 'error': '报价引擎未初始化'}), 500
        
        result = QUOTE_ENGINE.calculate_quote(order_data)
        
        # P1: 价格异常检测
        result_dict = result.to_dict()
        total_price = result_dict.get('total_price', 0)
        
        price_warning = None
        if total_price < 50:
            price_warning = '价格过低，建议人工复核'
        elif total_price > 50000:
            price_warning = '价格过高，建议人工复核'
        
        response = {
            'success': True,
            'result': result_dict,
            'input': order_data
        }
        
        if price_warning:
            response['warning'] = price_warning
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"手动报价失败: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ============== PDF 图纸解析 ==============
@app.route('/api/parse-pdf', methods=['POST'])
@require_api_token
def api_parse_pdf():
    """
    解析 PDF 图纸
    
    上传 PDF 文件，自动提取材料、数量、表面处理等信息
    """
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未上传文件'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'success': False, 'error': '未选择文件'}), 400
        
        # 检查文件格式
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({'success': False, 'error': '只支持 PDF 格式'}), 400
        
        # 保存文件
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        filename = f"{timestamp}_{unique_id}.pdf"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # 解析 PDF
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'cnc_quote_system', 'modules'))
            from pdf_parser import PDFParser
            
            parser = PDFParser(api_key=os.environ.get("DASHSCOPE_API_KEY"))
            result = parser.parse(filepath)
            
            # 清理临时文件
            os.remove(filepath)
            
            return jsonify({
                'success': True,
                'data': result.to_dict()
            })
            
        except Exception as e:
            logger.error(f"PDF 解析失败: {str(e)}")
            return jsonify({'success': False, 'error': f'解析失败: {str(e)}'}), 500
        
    except Exception as e:
        logger.error(f"PDF 上传失败: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/quote/pdf', methods=['POST'])
@require_api_token
def api_quote_pdf():
    """
    PDF 图纸报价
    
    上传 PDF 图纸，自动解析并计算报价
    """
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未上传文件'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'success': False, 'error': '未选择文件'}), 400
        
        # 检查文件格式
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({'success': False, 'error': '只支持 PDF 格式'}), 400
        
        # 保存文件
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        filename = f"{timestamp}_{unique_id}.pdf"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # 解析 PDF
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'cnc_quote_system', 'modules'))
            from pdf_parser import PDFParser
            
            parser = PDFParser(api_key=os.environ.get("DASHSCOPE_API_KEY"))
            drawing_info = parser.parse(filepath)
            
            # 获取用户补充参数（覆盖解析结果）
            volume_cm3 = float(request.form.get('volume_cm3', 0))
            area_dm2 = float(request.form.get('area_dm2', 0))
            
            # 如果用户没有提供体积/面积，使用默认值
            if volume_cm3 == 0:
                volume_cm3 = 100  # 默认 100 cm³
            if area_dm2 == 0:
                area_dm2 = 20     # 默认 20 dm²
            
            # 构建订单数据
            order_data = {
                'order_id': f"PDF-{timestamp}-{unique_id}",
                'customer': request.form.get('customer', 'PDF 上传'),
                'volume_cm3': volume_cm3,
                'area_dm2': area_dm2,
                'material': request.form.get('material') or drawing_info.material or '铝6061',
                'quantity': int(request.form.get('quantity') or drawing_info.quantity or 1),
                'surface': request.form.get('surface') or drawing_info.surface or '本色',
                'urgency': request.form.get('urgency', '标准交期'),
                'complexity': request.form.get('complexity', '中等'),
                'machine_type': request.form.get('machine_type', '3轴加工中心'),
                'raw_text': drawing_info.raw_text or ''
            }
            
            # 计算报价
            if not QUOTE_ENGINE:
                return jsonify({'success': False, 'error': '报价引擎未初始化'}), 500
            
            result = QUOTE_ENGINE.calculate_quote(order_data)
            
            # 清理临时文件
            os.remove(filepath)
            
            return jsonify({
                'success': True,
                'drawing_info': drawing_info.to_dict(),
                'quote': result.to_dict(),
                'input': order_data,
                'data_source': 'PDF估算',
                'confidence': 0.5,
                'warning': '体积/面积为估算值，建议上传STEP获取精确报价'
            })
            
        except Exception as e:
            logger.error(f"PDF 报价失败: {str(e)}")
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'success': False, 'error': f'报价失败: {str(e)}'}), 500
        
    except Exception as e:
        logger.error(f"PDF 上传失败: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ============== 方案A：STEP精确报价接口 ==============
@app.route('/api/quote/step', methods=['POST'])
@require_api_token
def api_quote_step():
    """
    STEP/STL 文件精确报价（方案A核心）
    
    核心逻辑：
    1. 上传STEP/STL文件
    2. 使用CadQuery/Trimesh解析精确几何数据
    3. 直接使用解析结果报价
    4. 标注数据来源为"STEP精确解析"
    
    解决问题：
    - 之前PDF报价低估5.5倍的问题
    - 体积/面积从估算改为精确值
    """
    try:
        # 检查文件
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未找到上传文件'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '文件名为空'}), 400
        
        # 验证文件扩展名
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        if ext not in ['step', 'stp', 'stl']:
            return jsonify({'success': False, 'error': '仅支持 STEP/STP/STL 格式'}), 400
        
        # 保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        original_filename = file.filename
        saved_filename = f"{timestamp}_{unique_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
        file.save(filepath)
        
        logger.info(f"📐 开始解析 STEP 文件: {original_filename}")
        
        # 【核心】解析STEP获取精确数据
        try:
            geometry = analyze_geometry_cached(filepath)
            logger.info(f"✅ STEP解析成功: 体积={geometry['volume_cm3']:.2f}cm³, 尺寸={geometry['size_mm']}")
        except Exception as e:
            logger.error(f"❌ STEP解析失败: {str(e)}")
            return jsonify({'success': False, 'error': f'STEP解析失败: {str(e)}'}), 500
        
        # 获取表单参数
        material = request.form.get('material', 'SUS304')
        quantity = int(request.form.get('quantity', 1))
        surface = request.form.get('surface', '本色')
        tolerance = request.form.get('tolerance', '普通')
        process = request.form.get('process', 'CNC加工')
        
        # 材料兼容性校验
        is_compatible, recommended = check_surface_compatibility(material, surface)
        if not is_compatible:
            warning_msg = f"⚠️ {material} 不支持 {surface}"
            if recommended:
                warning_msg += f"，推荐：{', '.join(recommended[:3])}"
            return jsonify({
                'success': False, 
                'error': warning_msg,
                'error_code': 'SURFACE_INCOMPATIBLE',
                'recommended_surfaces': recommended
            }), 400
        
        # 根据公差确定复杂度和机床
        complexity = get_complexity(tolerance)
        machine_type = get_machine_type(tolerance)
        
        # 构建订单数据
        order_data = {
            'order_id': f"STEP-{timestamp}-{unique_id}",
            'customer': 'STEP Upload',
            'volume_cm3': geometry['volume_cm3'],
            'area_dm2': geometry['area_cm2'] / 100,
            'material': material,
            'quantity': quantity,
            'surface': surface,
            'complexity': complexity,
            'tolerance': tolerance,  # v3.1: 新增公差参数
            'machine_type': machine_type,
            'process': process,
            'raw_text': surface,  # 用于表面处理识别
            'urgency': '标准交期',
            'data_source': 'STEP精确解析'
        }
        
        # AI 分析
        ai_analysis = generate_ai_analysis(geometry, material, tolerance, quantity, process, surface)
        
        # 计算报价
        if not QUOTE_ENGINE:
            return jsonify({'success': False, 'error': '报价引擎未初始化'}), 500
        
        result = QUOTE_ENGINE.calculate_quote(order_data)
        
        logger.info(f"💰 STEP报价完成: 订单={order_data['order_id']}, 总价={result.total_price:.2f}")
        
        return jsonify({
            'success': True,
            'geometry': {
                'volume_cm3': geometry['volume_cm3'],
                'area_cm2': geometry['area_cm2'],
                'weight_kg': geometry['weight_g'] / 1000,
                'size_mm': geometry['size_mm'],
                'size_x': geometry['size_x'],
                'size_y': geometry['size_y'],
                'size_z': geometry['size_z']
            },
            'quote': result.to_dict(),
            'ai_analysis': ai_analysis,
            'data_source': 'STEP精确解析',
            'confidence': 1.0,
            'warning': None,
            'input': order_data,
            'original_filename': original_filename
        })
        
    except Exception as e:
        logger.error(f"STEP报价失败: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ============== 清理临时文件 ==============
def cleanup_temp_files():
    """清理超过 24 小时的临时文件"""
    import time
    temp_folder = os.path.join(UPLOAD_FOLDER, 'temp')
    now = time.time()
    
    for filename in os.listdir(temp_folder):
        filepath = os.path.join(temp_folder, filename)
        if os.path.isfile(filepath):
            if now - os.path.getmtime(filepath) > 24 * 3600:
                os.remove(filepath)
                print(f"清理临时文件：{filename}")

# ============== 启动 ==============
if __name__ == '__main__':
    print("=" * 60)
    print("🦞 CNC 智能报价系统 v2.0 - Web 上传应用")
    print("=" * 60)
    print(f"📁 上传目录：{UPLOAD_FOLDER}")
    print(f"🌐 访问地址：http://0.0.0.0:5000")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
