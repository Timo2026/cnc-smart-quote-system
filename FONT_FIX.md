## 字体修复记录

### 问题
- PDF字体路径错误：指向不存在的 `/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc`
- 特殊符号无法显示

### 解决方案

#### 1. 字体库配置

| 语言 | 字体 | 状态 |
|------|------|------|
| 中文 | WenQuanYi Micro Hei | ✅ 系统已有 |
| 英文 | Liberation Sans | ✅ 系统已有 |
| 粗体 | Liberation Sans Bold | ✅ 系统已有 |
| 等宽 | Liberation Mono | ✅ 系统已有 |
| 衬线 | Liberation Serif | ✅ 系统已有 |

#### 2. 特殊符号处理

- 移除emoji符号（📦、⚙️、🔧、💰）
- 使用文字替代：[材料]、[工艺]、[流程]、[价格]

#### 3. 字体注册

```python
# 中文字体
pdfmetrics.registerFont(TTFont('WQY', '/usr/share/fonts/wqy-microhei/wqy-microhei.ttc'))

# 英文字体
pdfmetrics.registerFont(TTFont('Liberation', '/path/to/LiberationSans-Regular.ttf'))
pdfmetrics.registerFont(TTFont('LiberationBold', '/path/to/LiberationSans-Bold.ttf'))
```

### 验证结果

✅ 所有字体已正确注册
✅ PDF生成成功
✅ 中英文混合显示正常

---

*修复时间: 2026-04-02 12:33*