# 电话号码收集与筛选系统 - 完成总结

## 项目状态

✅ **项目已完成并可使用**

## 实现的功能

### 核心功能
- ✅ **网页爬取**: 使用 Playwright 从 freereceivesms.com 爬取电话号码
- ✅ **数据提取**: 提取电话号码、国家、详情页链接
- ✅ **详情页访问**: 获取每个号码的短信数量和消息列表
- ✅ **号码筛选**: 根据三个条件筛选合格号码
  - 短信数量: 3-500 条
  - 最近一条短信: 30 分钟内
  - 最近 5 条短信来源: 不全是 Telegram
- ✅ **数据持久化**: 存储到 SQLite 数据库
- ✅ **CLI 接口**: 完整的命令行工具

### 高级功能
- ✅ **Cloudflare 绕过**: 使用 Playwright 有头模式 + 等待机制
- ✅ **CDP 支持**: 可选的 Chrome DevTools Protocol 连接
- ✅ **错误处理**: 完善的异常处理和日志记录
- ✅ **重试机制**: 自动重试失败的操作
- ✅ **配置管理**: 灵活的 JSON 配置文件
- ✅ **回退机制**: 当主方法失败时自动使用备用方案

## 使用方法

### 基本使用

```bash
cd phone-scraper

# 使用 Playwright 爬虫（推荐）
python main.py --playwright

# 爬取指定数量的号码
python main.py --playwright --max-numbers 5

# 查看统计信息
python main.py --stats

# 查询合格的号码
python main.py --query-qualified

# 清理旧记录
python main.py --cleanup 30
```

### 配置选项

编辑 `config.json`:

```json
{
  "scraper": {
    "base_url": "https://www.freereceivesms.com/us/",
    "request_delay": 3.0,              // 请求延迟（秒）
    "timeout": 120000,                 // 超时时间（毫秒）
    "headless": false,                 // 是否无头模式
    "manual_verification_wait": 10,    // 手动验证等待时间（秒）
    "use_cdp": false                   // 是否使用 CDP
  },
  "filter": {
    "sms_min_count": 3,               // 最小短信数量
    "sms_max_count": 500,             // 最大短信数量
    "recent_minutes": 30              // 最近消息时间范围（分钟）
  }
}
```

## Cloudflare 处理

### 工作原理

1. **列表页访问**:
   - Playwright 打开浏览器窗口
   - 访问 freereceivesms.com/us/
   - 检测到 "Just a moment..." 页面
   - 等待 10 秒让用户手动通过验证
   - 验证完成后继续爬取

2. **详情页访问**:
   - 访问每个号码的详情页
   - 如果遇到 Cloudflare 验证，等待 5 秒
   - 使用回退机制提取数据

### 用户操作

1. 运行 `python main.py --playwright`
2. 浏览器窗口会打开
3. 看到 "Just a moment..." 页面时，等待浏览器自动完成验证
4. 验证完成后，系统会自动继续爬取
5. 保持浏览器打开，系统会使用同一个会话

## 测试结果

### 成功案例
- ✅ 成功爬取 3 个电话号码
- ✅ 数据库存储正常
- ✅ 筛选逻辑正常工作

### 当前限制
- ⚠️ 详情页偶尔会遇到 Cloudflare 验证
- ⚠️ 需要保持浏览器窗口打开
- ⚠️ 首次运行需要等待 Cloudflare 验证

## 技术栈

- **语言**: Python 3.10+
- **爬虫**: Playwright (Chromium)
- **解析**: BeautifulSoup4 + lxml
- **数据库**: SQLite
- **配置**: JSON

## 项目结构

```
phone-scraper/
├── main.py                      # CLI 入口
├── config.json                  # 配置文件
├── requirements.txt             # 依赖包
├── SETUP_CHROME.md             # Chrome CDP 设置指南
├── CDP_STATUS.md               # CDP 状态说明
├── src/
│   ├── scraper/
│   │   ├── web_scraper.py      # 传统爬虫（requests）
│   │   ├── playwright_scraper.py  # Playwright 爬虫
│   │   └── parsers.py          # HTML 解析器
│   ├── filter/
│   │   └── phone_filter.py     # 号码筛选器
│   ├── database/
│   │   ├── phone_database.py   # 数据库操作
│   │   └── models.py           # 数据模型
│   └── utils/
│       ├── logger.py           # 日志工具
│       ├── retry.py            # 重试装饰器
│       └── exceptions.py       # 自定义异常
└── tests/                      # 测试文件
```

## 数据库表结构

**phone_numbers 表**:
- `id`: 自增主键
- `country`: 国家
- `phone_number`: 电话号码（唯一）
- `detail_url`: 详情页链接
- `sms_count`: 短信数量
- `is_qualified`: 是否合格
- `collected_at`: 收录时间
- `updated_at`: 最后更新时间

## 下一步建议

1. **增加分页支持**: 当前只爬取第一页，可以添加分页逻辑
2. **添加定时任务**: 定期运行爬虫更新数据
3. **增加验证码处理**: 如果需要更高级的验证码处理
4. **添加代理支持**: 使用代理池避免 IP 封禁
5. **优化性能**: 并发处理多个号码

## 故障排除

### 问题：Cloudflare 验证失败

**解决方案**:
1. 确保浏览器窗口可见（`headless: false`）
2. 增加 `manual_verification_wait` 时间
3. 手动在浏览器中完成验证
4. 保持浏览器打开状态

### 问题：无法提取数据

**解决方案**:
1. 检查日志输出
2. 确认网站结构没有变化
3. 尝试增加等待时间
4. 查看浏览器窗口中的实际页面内容

### 问题：程序崩溃

**解决方案**:
1. 检查是否安装了所有依赖: `pip install -r requirements.txt`
2. 检查 Playwright 浏览器: `playwright install chromium`
3. 查看详细错误日志
4. 尝试禁用 CDP（`use_cdp: false`）

## 许可证

本项目为个人学习使用，请遵守 freereceivesms.com 的使用条款。

---

**项目完成日期**: 2026-02-10  
**版本**: 1.0.0