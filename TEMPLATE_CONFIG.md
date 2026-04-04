# 报价单模板配置 v4.0

## 默认发送规则

**非必要只发送 XLSX** ✅

---

## 模板版本

| 模板 | 版本 | 文件 |
|------|------|------|
| PDF极简版 | v4.0-simple | `quote_pdf_simple.py` |
| XLSX标准版 | v3.0-standard | `quote_xlsx_standard_template.py` |

---

## 使用方式

```python
# 默认只发送XLSX
from modules.quote_xlsx_standard_template import StandardQuoteXLSXGenerator

gen = StandardQuoteXLSXGenerator()
gen.generate(quote_data, 'output.xlsx')

# 需要PDF时使用极简版
from modules.quote_pdf_simple import SimpleQuotePDFGenerator

pdf_gen = SimpleQuotePDFGenerator()
pdf_gen.generate(quote_data, 'output.pdf')
```

---

## 极简PDF特点

1. 简洁布局，无复杂表格嵌套
2. 使用系统字体，避免乱码
3. 空值显示为"-"
4. 总价高亮显示

---

*配置时间: 2026-04-02 13:01*