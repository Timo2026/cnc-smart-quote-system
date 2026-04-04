# QQ报价集成说明

## 集成位置

QQ机器人处理报价的入口文件需要调用 `QuoteWorkflow`

## 集成代码

```python
import sys
sys.path.insert(0, '/home/admin/.openclaw/workspace/cnc_quote_system')

from quote_workflow import QuoteWorkflow

# 在报价完成后调用
def handle_quote_complete(quote_result: dict, channel: str = 'qq'):
    """报价完成后的处理"""
    
    workflow = QuoteWorkflow()
    result = workflow.process_quote(quote_result)
    
    if channel == 'qq':
        # QQ机器人
        return workflow.get_qq_message(quote_result, result)
    elif channel == 'email':
        # 邮件发送
        email = quote_result.get('email')
        if email:
            return workflow.send_email(
                email, 
                quote_result,
                result.get('pdf_path'),
                result.get('xlsx_path')
            )
    
    return result
```

## 触发时机

1. 用户上传STEP文件
2. 收集5个参数
3. 执行报价
4. **调用工作流生成PDF/XLSX**
5. 返回报价结果+文件

---

🦫 海狸