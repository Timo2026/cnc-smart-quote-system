---
name: cnc-smart-quote-system
version: 1.0.0
slug: cnc-smart-quote-system
description: "🦫 带思考的CNC智能报价系统 - 苏格拉底探明 + 多模型对抗验证"
author: Timo2026
license: MIT
tags:
  - cnc
  - quote
  - ai
  - socratic
  - adversarial
  - manufacturing
repository: https://github.com/Timo2026/cnc-smart-quote-system
---

# 🦫 CNC智能报价系统

> **靠得住、能干事、在状态**

一个会"思考"的CNC零件报价系统，基于苏格拉底探明 + 多模型对抗验证

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🧠 **苏格拉底探明** | 5参数智能收集，收敛度可视化 |
| ⚔️ **多模型对抗验证** | 4模型辩论，确保报价合理性 |
| 📊 **任务复杂度自适应** | 简单任务秒级响应，复杂任务深度处理 |
| 🔍 **工艺智能识别** | 自动判断CNC/冲压/压铸等工艺 |
| 📝 **实战教程** | 每次报价生成完整技术文档 |

## 🚀 快速开始

```bash
# 安装依赖
pip install flask cadquery trimesh requests numpy

# 启动报价系统
python cnc_quote_upload_app_v2.py

# 启动对抗引擎
python skills/adversarial-engine/server.py
```

## 📁 项目结构

```
cnc-smart-quote-system/
├── cnc_quote_upload_app_v2.py   # Flask主服务
├── cnc_quote_system/            # 报价引擎
├── skills/
│   ├── cnc-quick-probe/         # 快速探明
│   ├── smart-scheduler/         # 智能调度器
│   └── adversarial-engine/      # 对抗引擎
└── tutorials/                   # 实战教程
```

## 📜 许可证

MIT License

---

🦫 **海狸** | 靠得住、能干事、在状态