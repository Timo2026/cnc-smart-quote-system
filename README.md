# CNC 智能报价系统 - P0 开发进度

**版本**: v1.0  
**状态**: ✅ 核心模块开发完成  
**最后更新**: 2026-03-09

---

## 📁 项目结构

```
cnc_quote_system/
├── config/                          # 配置文件目录
│   ├── surface_keywords.json        # ✅ 表面处理关键词配置 (11 种类型，70+ 关键词)
│   ├── surface_pricing.json         # ✅ 表面处理价格表 (11 种类型)
│   ├── material_pricing.json        # ✅ 材料价格表 (铝合金/不锈钢/碳钢/铜/塑料)
│   └── machining_rules.json         # ✅ 加工费规则 (时薪/复杂度/批量折扣)
├── quote_engine.py                  # ✅ 报价引擎核心模块
├── risk_control.py                  # ✅ 风险控制模块
├── database/                        # 数据库目录
│   └── risk_control.db              # 审核任务数据库 (自动生成)
├── logs/                            # 日志目录
└── README.md                        # 本文档
```

---

## ✅ P0 已完成模块

### 1. 配置文件 (config/)

| 文件 | 内容 | 状态 |
|------|------|------|
| `surface_keywords.json` | 11 种表面处理类型，70+ 关键词 (支持精确/部分/缩写匹配) | ✅ 完成 |
| `surface_pricing.json` | 11 种表面处理价格 (基础价 + 颜色附加 + 类型附加 + 最低收费) | ✅ 完成 |
| `material_pricing.json` | 7 类材料价格 (铝合金/不锈钢/碳钢/黄铜/紫铜/塑料) | ✅ 完成 |
| `machining_rules.json` | 加工费规则 (5 种机床时薪/4 级复杂度/批量折扣/加急费用) | ✅ 完成 |

### 2. 报价引擎 (quote_engine.py)

**核心功能**:
- ✅ 本地规则引擎 (关键词匹配 + 置信度计算)
- ✅ 材料费计算 (体积 × 密度 × 单价)
- ✅ 加工费计算 (时间估算 × 时薪 × 复杂度)
- ✅ 表面处理费计算 (面积 × 单价 + 附加费)
- ✅ 异常检测 (UNKNOWN 自动标记人工审核)
- ✅ 低置信度检测 (<0.5 自动标记人工审核)
- ✅ 批量折扣和加急费用计算
- ✅ 最低订单金额检查

**测试结果**:
```
测试订单 1 (正常识别): 阳极氧化，置信度 0.96，总价¥310.11 ✅
测试订单 2 (UNKNOWN): 标记人工审核，总价¥0 ✅
测试订单 3 (低置信度): 置信度 0.23，标记人工审核，总价¥456.22 ✅
```

### 3. 风险控制模块 (risk_control.py)

**核心功能**:
- ✅ UNKNOWN 情况处理 (自动创建审核任务)
- ✅ 低置信度处理 (<0.5 自动创建审核任务)
- ✅ 审核任务数据库 (SQLite 持久化)
- ✅ 管理员通知 (飞书卡片支持)
- ✅ 审核流程 (批准/拒绝/转交)
- ✅ 审核历史 (用于 P1 训练)
- ✅ 审核统计 (待审核数/平均时长等)

**测试结果**:
```
创建审核任务：REVIEW-20260309085610-TEST-RISK-001 ✅
待审核任务数：1 ✅
审核统计：pending=1, approved=0, rejected=0 ✅
```

---

## 🔴 关键风险控制逻辑

### UNKNOWN 表面处理处理流程

```python
if surface_type == "UNKNOWN":
    # 1. 内部计算暂为 0
    price = 0
    
    # 2. 🔴 必须打上人工审核标签
    flag = "MANUAL_REVIEW_REQUIRED"
    
    # 3. 发送通知给管理员
    alert_admin()
    
    # 4. ❌ 禁止自动发送报价单给客户
    # (不执行 send_quote_to_customer())
    
    # 5. 记录到数据库 (用于后续分析)
    save_to_db(status="PENDING_MANUAL_REVIEW")
```

**这是 P0 阶段的"安全阀"，确保不会错误报价导致亏损！**

---

## 📊 配置详情

### 表面处理类型 (11 种)

| 类型 | 关键词示例 | 基础价格 |
|------|----------|---------|
| 阳极氧化 | 阳极/氧化/anodizing/ano | ¥0.8/dm² |
| 镀锌 | 镀锌/zinc/zn/白锌/彩锌 | ¥0.6/dm² |
| 镀镍 | 镀镍/nickel/ni/化学镍 | ¥1.2/dm² |
| 镀铬 | 镀铬/chrome/cr/硬铬 | ¥1.5/dm² |
| 发黑 | 发黑/发蓝/black oxide | ¥0.4/dm² |
| 喷砂 | 喷砂/sandblast/抛丸 | ¥0.5/dm² |
| 抛光 | 抛光/polish/镜面/拉丝 | ¥0.8/dm² |
| 粉末喷涂 | 粉末喷涂/喷粉/powder coating | ¥1.0/dm² |
| 电泳 | 电泳/electrophoresis/ed | ¥1.2/dm² |
| 钝化 | 钝化/passivation | ¥0.5/dm² |
| 本色 | 本色/不做处理/无需处理 | ¥0/dm² |

### 材料价格 (部分)

| 材料类型 | 牌号 | 单价 (元/kg) | 密度 (g/cm³) |
|---------|------|------------|------------|
| 铝合金 | 6061 | ¥25 | 2.7 |
| 铝合金 | 7075 | ¥45 | 2.8 |
| 不锈钢 | 304 | ¥18 | 7.9 |
| 不锈钢 | 316 | ¥28 | 7.9 |
| 碳钢 | 45#钢 | ¥8 | 7.8 |
| 黄铜 | H62 | ¥48 | 8.5 |
| 紫铜 | T2 | ¥62 | 8.9 |

### 机床时薪

| 机床类型 | 时薪 (元/h) |
|---------|-----------|
| 3 轴加工中心 | ¥80 |
| 4 轴加工中心 | ¥120 |
| 5 轴加工中心 | ¥200 |
| 车床 | ¥60 |
| 车铣复合 | ¥150 |

---

## 🚀 下一步待开发模块

| 模块 | 文件 | 优先级 | 预计工作量 |
|------|------|--------|-----------|
| 邮件接收 | email_receiver.py | P0 | ✅ 已完成 (之前) |
| 数据提取 | data_extractor.py | P0 | 1-2 天 |
| 管理员通知 | admin_notifier.py | P0 | 0.5 天 (部分已在 risk_control.py 实现) |
| 飞书集成 | feishu_integration.py | P0 | 1 天 |
| 邮件发送 | email_sender.py | P1 | 1-2 天 |
| 任务调度 | task_scheduler.py | P1 | 2 天 |
| RAG 引擎 | rag_engine.py | P1 | 3-5 天 |
| 混合决策 | p1_hybrid_engine.py | P1 | 2-3 天 |

---

## 🧪 测试指南

### 运行报价引擎测试

```bash
cd /home/admin/.openclaw/workspace/cnc_quote_system
python3 quote_engine.py
```

### 运行风险控制测试

```bash
cd /home/admin/.openclaw/workspace/cnc_quote_system
python3 risk_control.py
```

### 查看审核任务

```bash
cd /home/admin/.openclaw/workspace/cnc_quote_system
sqlite3 database/risk_control.db "SELECT * FROM review_tasks;"
```

---

## 📝 使用说明

### 调用报价引擎

```python
from quote_engine import OpenClawQuoteEngine

# 初始化引擎
config_dir = "/path/to/config"
engine = OpenClawQuoteEngine(config_dir)

# 准备订单数据
order_data = {
    "order_id": "ORD-20260309-001",
    "customer": "XXX 公司",
    "material": "铝 6061",
    "volume_cm3": 100,
    "area_dm2": 20,
    "quantity": 10,
    "machine_type": "3 轴加工中心",
    "complexity": "中等",
    "urgency": "标准交期",
    "raw_text": "需要阳极氧化处理，黑色"
}

# 计算报价
result = engine.calculate_quote(order_data)

# 检查结果
if result.requires_manual_review:
    print("⚠️ 需要人工审核")
else:
    print(f"✅ 报价完成：¥{result.total_price}")
```

### 处理人工审核

```python
from risk_control import RiskControl, AdminNotifier

# 初始化
notifier = AdminNotifier(feishu_webhook="YOUR_WEBHOOK_URL")
risk_control = RiskControl("database/risk_control.db", notifier)

# 获取待审核任务
pending_tasks = risk_control.get_pending_tasks()

# 审核批准
risk_control.approve_review(
    task_id="REVIEW-20260309-001",
    reviewer="Timo",
    corrected_surface_type="阳极氧化",
    notes="确认为黑色阳极氧化"
)
```

---

## ⚠️ 注意事项

1. **配置文件必须存在**: 确保 config/ 目录下所有 JSON 文件存在且格式正确
2. **数据库目录权限**: 确保 database/ 目录可写
3. **日志目录**: 确保 logs/ 目录存在 (用于后续日志记录)
4. **飞书 Webhook**: 如需飞书通知，需配置有效的 Webhook URL
5. **价格调整**: 配置文件中的价格仅供参考，实际使用时请根据业务情况调整

---

## 📞 联系与支持

**项目负责人**: Timo (曹冬冬)  
**开发**: AI Agent  
**文档版本**: v1.0  
**最后更新**: 2026-03-09

---

**P0 核心模块开发完成！准备进入集成测试阶段！** 🎉
