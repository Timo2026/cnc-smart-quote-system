#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
方案A实施：STEP优先报价

核心改动：
1. 新增 /api/quote/step 接口 - STEP精确报价
2. 修改 /api/quote/pdf 接口 - PDF仅提取材料信息，体积标记为估算
3. 报价结果标注数据来源

集成到 cnc_quote_upload_app_v2.py
"""

# ============ 方案A改动点 ============

"""
【改动1】ALLOWED_EXTENSIONS 已包含 step/stp/stl ✅

【改动2】在 cnc_quote_upload_app_v2.py 中新增接口：

@app.route('/api/quote/step', methods=['POST'])
@require_api_token
def api_quote_step():
    '''
    STEP/STL 文件精确报价
    
    核心逻辑：
    1. 上传STEP/STL文件
    2. 使用CadQuery/Trimesh解析精确几何数据
    3. 直接使用解析结果报价
    4. 标注数据来源为"STEP解析"
    '''
    try:
        # 检查文件
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未找到上传文件'}), 400
        
        file = request.files['file']
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        
        if ext not in ['step', 'stp', 'stl']:
            return jsonify({'success': False, 'error': '仅支持 STEP/STL 格式'}), 400
        
        # 保存文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        saved_filename = f"{timestamp}_{unique_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
        file.save(filepath)
        
        # 【核心】解析STEP获取精确数据
        geometry = analyze_geometry_cached(filepath)
        
        # 获取表单参数
        material = request.form.get('material', 'SUS304')
        quantity = int(request.form.get('quantity', 1))
        surface = request.form.get('surface', '本色')
        tolerance = request.form.get('tolerance', '普通')
        
        # 构建订单数据
        order_data = {
            'order_id': f"STEP-{timestamp}-{unique_id}",
            'customer': 'STEP Upload',
            'volume_cm3': geometry['volume_cm3'],
            'area_dm2': geometry['area_cm2'] / 100,
            'material': material,
            'quantity': quantity,
            'surface': surface,
            'complexity': get_complexity(tolerance),
            'machine_type': get_machine_type(tolerance),
            'data_source': 'STEP精确解析'
        }
        
        # 计算报价
        result = QUOTE_ENGINE.calculate_quote(order_data)
        
        return jsonify({
            'success': True,
            'geometry': geometry,
            'quote': result.to_dict(),
            'data_source': 'STEP精确解析',
            'input': order_data
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


【改动3】修改 /api/quote/pdf 接口

在返回结果中增加：
- 'data_source': 'PDF估算（建议上传STEP确认）'
- 'warning': '体积/面积为估算值，建议上传STEP获取精确报价'

【改动4】报价结果显示数据来源

在返回JSON中统一增加字段：
{
    'data_source': 'STEP精确解析' | 'PDF估算',
    'confidence': 1.0 | 0.5,
    'warning': null | '建议上传STEP确认'
}
"""

# ============ 测试用例 ============

TEST_CASES = """
1. 上传STEP文件 → 调用 /api/quote/step
   预期：使用解析数据，data_source='STEP精确解析'

2. 上传PDF文件 → 调用 /api/quote/pdf
   预期：使用估算数据，data_source='PDF估算'，返回警告

3. 对比测试：
   同一零件分别上传STEP和PDF
   预期：STEP报价应为PDF的2-3倍（之前低估的修正）
"""

if __name__ == '__main__':
    print("方案A改动说明")
    print("=" * 60)
    print("1. 已有: analyze_geometry() 函数可解析STEP/STL")
    print("2. 需新增: /api/quote/step 接口")
    print("3. 需修改: /api/quote/pdf 返回数据来源标识")
    print("=" * 60)
    print("预计改动时间: 30分钟")