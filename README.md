# Phone Number Scraper

自动从 freereceivesms.com 网站收集和筛选可用电话号码的工具。

## 功能特性

- ✅ 自动爬取电话号码列表（支持分页）
- ✅ 提取每个号码的短信接收情况
- ✅ 根据预设规则筛选合格号码：
  - 短信数量在 3-500 条之间
  - 最近一条短信在 30 分钟内
  - 最近 5 条短信来源不全是 Telegram
- ✅ 存储到 SQLite 数据库
- ✅ 支持配置自定义参数
- ✅ 错误重试机制
- ✅ 详细的日志记录

## 安装

### 环境要求
- Python 3.10 或更高版本
- 网络连接

### 安装步骤

```bash
# 1. 克隆或下载项目
cd phone-scraper

# 2. 安装依赖
pip install -r requirements.txt

# 3. 验证安装
python -c "import requests, bs4; print('Installation successful!')"
```

## 快速开始

### 1. 使用默认配置运行

```bash
# 运行爬虫（使用默认配置）
python main.py

# 查询合格的号码
python main.py --query-qualified

# 查看统计信息
python main.py --stats
```

### 2. 使用自定义配置

```bash
# 使用自定义配置文件
python main.py --config custom_config.json

# 设置请求延迟（覆盖配置文件）
python main.py --delay 3.0

# 启用详细日志
python main.py --verbose
```

### 3. 管理数据

```bash
# 清理 30 天前的旧记录
python main.py --cleanup 30

# 限制处理的号码数量
python main.py --max-numbers 50
```

## 配置

创建或编辑 `config.json` 文件：

```json
{
  "scraper": {
    "base_url": "https://www.freereceivesms.com/us/",
    "request_delay": 5.0,
    "timeout": [10, 30],
    "max_retries": 1,
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
  },
  "filter": {
    "sms_min_count": 3,
    "sms_max_count": 500,
    "recent_minutes": 30,
    "max_telegram_ratio": 1.0
  },
  "database": {
    "db_path": "phone_numbers.db",
    "auto_create": true,
    "auto_migrate": true
  },
  "logging": {
    "level": "INFO",
    "format": "[%(asctime)s] [%(levelname)s] %(message)s",
    "file": null
  }
}
```

### 配置参数说明

#### Scraper 配置
- `base_url`: 基础 URL（默认：美国）
- `request_delay`: 请求延迟（秒），避免被封（默认：5.0）
- `timeout`: 连接和读取超时（秒），格式：[连接超时, 读取超时]
- `max_retries`: 最大重试次数（默认：1）
- `user_agent`: 自定义 User-Agent

#### Filter 配置
- `sms_min_count`: 最小短信数量（不包含，默认：3）
- `sms_max_count`: 最大短信数量（不包含，默认：500）
- `recent_minutes`: 最近短信的时间窗口（分钟，默认：30）
- `max_telegram_ratio`: Telegram 来源的最大比例（0-1，默认：1.0）

#### Database 配置
- `db_path`: 数据库文件路径
- `auto_create`: 自动创建表
- `auto_migrate`: 自动执行迁移

## 命令行选项

```bash
python main.py [OPTIONS]

选项:
  --config, -c FILE    配置文件路径（默认：config.json）
  --delay, -d SECONDS  请求延迟（秒），覆盖配置文件
  --max-numbers, -m N  最多处理的号码数量
  --verbose, -v        启用详细日志（DEBUG 级别）
  --help               显示帮助信息

命令:
  --query-qualified, -q    查询并显示合格的号码
  --stats, -s              显示数据库统计信息
  --cleanup DAYS           删除 N 天前的旧记录
```

## 使用示例

### 示例 1：基本使用

```bash
# 1. 运行爬虫
python main.py

# 2. 查看结果
python main.py --query-qualified

# 输出示例：
# ================================================================================
# QUALIFIED PHONE NUMBERS
# ================================================================================
# Country    Phone Number        SMS Count  Updated
# --------------------------------------------------------------------------------
# US         +15551234567        100        2026-02-10 09:30:00
# US         +15559876543        75         2026-02-10 09:25:00
# ================================================================================
# Total: 2 qualified numbers
# ================================================================================
```

### 示例 2：自定义阈值

创建 `custom_config.json`：

```json
{
  "filter": {
    "sms_min_count": 10,
    "sms_max_count": 200,
    "recent_minutes": 60
  }
}
```

运行：

```bash
python main.py --config custom_config.json
```

### 示例 3：定期监控

使用 cron 或 Task Scheduler 定期执行：

```bash
# 每天凌晨 2 点运行（Linux/Mac）
0 2 * * * cd /path/to/phone-scraper && python main.py >> daily.log 2>&1

# Windows 任务计划程序
schtasks /create /tn "PhoneScraper" /tr "python D:\phone-scraper\main.py" /sc daily /st 02:00
```

## 项目结构

```
phone-scraper/
├── main.py                    # CLI 入口
├── config.json                # 配置文件
├── requirements.txt           # 依赖包
├── README.md                  # 项目说明
├── src/
│   ├── scraper/               # 爬虫模块
│   │   ├── __init__.py
│   │   ├── web_scraper.py     # 网页爬取
│   │   └── parsers.py         # HTML 解析
│   ├── filter/                # 筛选模块
│   │   ├── __init__.py
│   │   └── phone_filter.py    # 号码筛选
│   ├── database/              # 数据库模块
│   │   ├── __init__.py
│   │   ├── phone_database.py  # 数据库操作
│   │   └── models.py          # 数据模型
│   └── utils/                 # 工具模块
│       ├── __init__.py
│       ├── logger.py          # 日志工具
│       ├── retry.py           # 重试装饰器
│       └── exceptions.py      # 异常定义
├── tests/                     # 测试文件
│   ├── test_scraper.py
│   ├── test_filter.py
│   ├── test_database.py
│   └── test_integration.py
└── phone_numbers.db           # SQLite 数据库（运行时生成）
```

## 故障排除

### 问题 1：连接超时

**症状**：请求超时错误

**解决方案**：
```bash
# 增加超时时间
# 编辑 config.json：
{
  "scraper": {
    "timeout": [20, 60]
  }
}
```

### 问题 2：请求过多（429 错误）

**症状**：网站返回 429 错误

**解决方案**：
```bash
# 增加请求延迟
python main.py --delay 10
```

### 问题 3：解析错误

**症状**：无法解析页面内容

**解决方案**：
```bash
# 启用详细日志查看错误详情
python main.py --verbose

# 检查网站结构是否变化
# 可能需要更新 parsers.py 中的选择器
```

### 问题 4：数据库锁定

**症状**：数据库锁定错误

**解决方案**：
```bash
# 确保没有其他进程在使用数据库
# 或使用 WAL 模式
sqlite3 phone_numbers.db "PRAGMA journal_mode=WAL;"
```

## 最佳实践

1. **遵守网站政策**
   - 遵守网站的 robots.txt
   - 不要过于频繁地请求
   - 考虑添加 User-Agent

2. **定期清理**
   ```bash
   # 每周清理旧记录
   python main.py --cleanup 7
   ```

3. **监控性能**
   ```bash
   # 使用 --stats 查看统计信息
   python main.py --stats
   ```

4. **备份数据库**
   ```bash
   # 定期备份数据库
   cp phone_numbers.db phone_numbers_backup_$(date +%Y%m%d).db
   ```

5. **使用配置文件**
   - 使用配置文件管理设置
   - 避免在命令行中传递敏感信息

## 常见问题

**Q: 如何修改网站 URL？**  
A: 在 `config.json` 中修改 `scraper.base_url`

**Q: 如何更改短信数量阈值？**  
A: 在 `config.json` 中修改 `filter.sms_min_count` 和 `filter.sms_max_count`

**Q: 数据库存储在哪里？**  
A: 默认在当前目录的 `phone_numbers.db`

**Q: 如何导出数据？**  
A: 可以使用 SQLite 工具导出，或修改 main.py 添加导出功能

**Q: 可以爬取其他国家的号码吗？**  
A: 修改 `base_url` 为其他国家的路径（如 `/uk/`, `/ca/`）

**Q: 系统会自动更新吗？**  
A: 不会，需要手动运行或设置定时任务

## 开发

### 运行测试

```bash
# 运行所有测试
python -m pytest tests/ -v

# 运行特定测试
python -m pytest tests/test_filter.py -v
```

### 代码结构

- **scraper**: 负责网页爬取和 HTML 解析
- **filter**: 负责号码质量筛选
- **database**: 负责数据持久化
- **utils**: 提供日志、重试等工具函数

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！