---
name: cnc-smart-quote-system
version: 1.0.0
description: "🦫 带思考的CNC智能报价系统 - 苏格拉底探明 + 多模型对抗验证"
author: 海狸 🦫
license: MIT
---

# 🦫 CNC智能报价系统

> **靠得住、能干事、在状态**
> 
> 一个会"思考"的CNC零件报价系统，基于苏格拉底探明 + 多模型对抗验证

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🧠 **苏格拉底探明** | 5参数智能收集，收敛度可视化 |
| ⚔️ **多模型对抗验证** | 4模型辩论，确保报价合理性 |
| 📊 **任务复杂度自适应** | 简单任务秒级响应，复杂任务深度处理 |
| 🔍 **工艺智能识别** | 自动判断CNC/冲压/压铸等工艺 |
| 📝 **实战教程** | 每次报价生成完整技术文档 |

---

## 📐 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    智能任务调度器                                │
│                   smart-scheduler                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  用户输入（STEP/PDF/描述）                                       │
│       ↓                                                         │
│  任务复杂度预判 → simple / complex                              │
│       ↓                                                         │
│  ┌─────────────┐     ┌─────────────────────────────────┐       │
│  │   simple    │     │          complex                │       │
│  │  秒级响应   │     │  苏格拉底探明 → 参数收集         │       │
│  │             │     │       ↓                         │       │
│  │  直接报价   │     │  多模型对抗 → 辩论验证           │       │
│  │             │     │       ↓                         │       │
│  │             │     │  共识输出（最多5轮）             │       │
│  └─────────────┘     └─────────────────────────────────┘       │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│                      报价引擎                                   │
│                   quote-engine                                  │
│                                                                 │
│  材料费 = 体积 × 密度 × 单价                                    │
│  加工费 = 面积 × 系数 + 装夹费                                  │
│  表面费 = 面积 × 单价                                           │
│  总价 = 材料费 + 加工费 + 表面费                                │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│                      对抗引擎                                   │
│                 adversarial-engine                              │
│                                                                 │
│  架构师(qwen3-coder-next) → 提出方案                           │
│  工程师(qwen3-coder-plus)  → 代码验证                           │
│  安全官(kimi-k2.5)         → 漏洞攻击                           │
│  仲裁者(MiniMax-M2.5)      → 共识判定                           │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 快速开始

### 1. 环境要求

```
Python 3.8+
Flask
cadquery
trimesh
requests
```

### 2. 安装依赖

```bash
pip install flask cadquery trimesh requests numpy
```

### 3. 启动服务

```bash
# 启动报价系统
python cnc_quote_upload_app_v2.py

# 启动对抗引擎
python adversarial-engine/server.py

# 启动智能调度器
python smart-scheduler/scheduler.py
```

### 4. API调用

```python
import requests

# 认证Token
headers = {"Authorization": "Bearer your_token"}

# 上传STEP文件并报价
files = {'file': ('part.stp', open('part.stp', 'rb'), 'application/octet-stream')}
data = {
    'material': '304不锈钢',
    'quantity': '10',
    'tolerance': '±0.05mm',
    'surfaceFinish': '喷砂',
    'partName': '测试零件'
}

resp = requests.post(
    "http://localhost:5000/api/quote",
    headers=headers,
    files=files,
    data=data
)

print(resp.json())
```

---

## 📁 项目结构

```
cnc-smart-quote-system/
├── README.md                    # 本文档
├── cnc_quote_upload_app_v2.py   # Flask主服务
├── cnc_quote_system/            # 报价引擎
│   ├── quote_engine.py          # 报价计算
│   ├── hybrid_retriever.py      # 混合检索
│   └── risk_control.py          # 风险控制
├── skills/
│   ├── cnc-quick-probe/         # 快速探明Skill
│   │   ├── SKILL.md
│   │   └── main.py
│   ├── smart-scheduler/         # 智能调度器
│   │   ├── SKILL.md
│   │   ├── scheduler.py         # 主调度
│   │   ├── debate_verifier.py   # 辩论验证
│   │   └── resource_locator.py  # 资源定位
│   └── adversarial-engine/      # 对抗引擎
│       ├── SKILL.md
│       ├── engine.py            # 同步引擎
│       ├── async_engine.py      # 异步引擎
│       └── server.py            # WebSocket服务
└── tutorials/                   # 实战教程
    ├── 冲压件报价案例.md
    └── CNC件报价案例.md
```

---

## 🧠 核心算法

### 苏格拉底探明（5参数收敛）

```python
class QuickProbe:
    """快速探明5参数"""
    
    PARAMS = ['material', 'quantity', 'tolerance', 'surface', 'ra']
    
    def get_convergence(self):
        """计算收敛度"""
        filled = sum(1 for p in self.PARAMS if self.params.get(p))
        return filled / 5.0
    
    def can_quote(self):
        """是否可以报价"""
        return self.get_convergence() >= 0.8
```

### 多模型对抗验证

```python
class DebateVerifier:
    """多模型辩论验证器"""
    
    MAX_ROUNDS = 5           # 最多5轮
    CONSENSUS_THRESHOLD = 0.7  # 收敛度阈值
    
    def should_trigger(self, task_result, confidence):
        """按需触发辩论"""
        # 高价值关键词
        if any(kw in task_result for kw in ['设计', '分析', '验证']):
            return True
        # 低置信度
        if confidence < 0.8:
            return True
        return False
```

### 报价计算

```python
def calculate_quote(volume, area, material, tolerance, quantity):
    """报价计算"""
    
    # 材料费
    density = MATERIAL_DENSITY[material]  # g/cm³
    unit_price = MATERIAL_PRICE[material]  # 元/kg
    material_cost = volume * density / 1000 * unit_price
    
    # 加工费
    complexity = get_complexity_factor(tolerance)
    machining_cost = area * 50 * complexity + 100
    
    # 总价
    total = material_cost + machining_cost
    
    return {
        'material_cost': material_cost,
        'machining_cost': machining_cost,
        'total_price': total,
        'unit_price': total / quantity
    }
```

---

## 📊 实战案例

### 案例1：冲压件识别

**输入**：H10002A10+HVIL+terminal，体积0.0192 cm³，技术要求"冲裁成型"

**系统判断**：
- ⚠️ 微型零件（体积<0.1 cm³）
- ⚠️ 冲压件，非CNC加工
- ⚠️ 自动化报价失灵

**输出**：建议联系冲压厂，参考价格¥50-100/件

### 案例2：标准CNC报价

**输入**：X90防水工装，体积10.69 cm³，304不锈钢，±0.05mm

**系统判断**：
- ✅ 中型薄板件
- ✅ 标准CNC加工
- ✅ 报价引擎正常

**输出**：¥239.17/件，交期3天

---

## 🔧 配置说明

### 材料配置

```python
MATERIAL_DENSITY = {
    '304不锈钢': 7.93,
    '316不锈钢': 7.98,
    '6061铝合金': 2.70,
    'H62黄铜': 8.50,
}

MATERIAL_PRICE = {
    '304不锈钢': 25.0,  # 元/kg
    '316不锈钢': 45.0,
    '6061铝合金': 20.0,
    'H62黄铜': 50.0,
}
```

### API认证

```python
API_TOKENS = {
    "cnc_quote_api_token": "your_secure_token"
}
```

---

## 📝 更新日志

### v1.0.0 (2026-04-02)

- ✅ 苏格拉底探明5参数收集
- ✅ 多模型对抗验证引擎
- ✅ 任务复杂度自适应
- ✅ 工艺智能识别
- ✅ 实战教程生成

---

## 📜 许可证

MIT License

---

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

## 📞 联系方式

- GitHub: https://github.com/Timo2026/cnc-smart-quote-system
- Gitee: https://gitee.com/timo2026/cnc-smart-quote-system

---

🦫 **海狸** | 靠得住、能干事、在状态