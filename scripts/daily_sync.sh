#!/bin/bash
# 每日报价数据同步到教练系统
# 执行时间: 每天22:00

DATE=$(date +%Y-%m-%d)
LOG_FILE="/home/admin/.openclaw/workspace/cnc_quote_system/logs/daily_sync.log"

echo "=== $DATE 每日数据同步 ===" >> $LOG_FILE

# 1. 统计今日报价数据
STATS=$(sqlite3 /home/admin/.openclaw/workspace/data/training_quotes.db "
SELECT 
    COUNT(*) as total,
    COUNT(CASE WHEN date(imported_at) = date('now') THEN 1 END) as today_new
FROM training_quotes;
")

echo "数据统计: $STATS" >> $LOG_FILE

# 2. 导出今日新增数据（JSON格式）
OUTPUT_FILE="/home/admin/.openclaw/workspace/data/daily_export_$DATE.json"
sqlite3 /home/admin/.openclaw/workspace/data/training_quotes.db "
SELECT json_group_array(
    json_object(
        'record_id', record_id,
        'material', material,
        'volume_cm3', volume_cm3,
        'quantity', quantity,
        'unit_price', real_unit_price,
        'total_price', real_total_price,
        'complexity', complexity,
        'tolerance', tolerance
    )
) FROM training_quotes 
WHERE date(imported_at) = date('now');
" > $OUTPUT_FILE 2>/dev/null

if [ -s $OUTPUT_FILE ]; then
    echo "✅ 导出文件: $OUTPUT_FILE ($(wc -c < $OUTPUT_FILE) bytes)" >> $LOG_FILE
else
    echo "⚠️ 今日无新增数据" >> $LOG_FILE
fi

# 3. 发送到教练系统（待配置目标地址）
# TODO: 配置教练系统API地址后启用
# curl -X POST "http://coach-system/api/training-data" -d @$OUTPUT_FILE

echo "同步完成" >> $LOG_FILE
