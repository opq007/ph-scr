# CDP 使用说明

## CDP 连接状态

✅ **列表页连接**: 成功  
⚠️ **详情页连接**: 遇到 Cloudflare 验证

## 问题分析

虽然 CDP 可以成功连接到 Chrome 浏览器并获取电话号码列表，但在访问详情页时仍然会遇到 Cloudflare 验证。这是因为：

1. **首次访问限制**: 即使使用 CDP，首次访问新页面仍需通过 Cloudflare 验证
2. **会话隔离**: 详情页可能需要额外的验证步骤
3. **Cookie 状态**: Cookie 可能没有正确传递或已过期

## 推荐方案

### 方案 1: 不使用 CDP（当前推荐）

直接使用 Playwright 启动新浏览器，这样可以：

✅ 更稳定 - 不依赖外部浏览器  
✅ 更可靠 - 完全控制浏览器状态  
✅ 更简单 - 无需额外配置  

**使用方法**:
```bash
# 修改 config.json，设置 use_cdp 为 false
python main.py --playwright
```

### 方案 2: 预先验证（使用 CDP）

如果您想使用 CDP，需要先在浏览器中预先验证：

1. **启动 Chrome 并启用 CDP**:
   ```cmd
   chrome.exe --remote-debugging-port=9222
   ```

2. **在浏览器中访问 freereceivesms.com**:
   - 访问 `https://www.freereceivesms.com/us/`
   - 通过 Cloudflare 验证
   - 浏览几个号码的详情页
   - 保持浏览器打开

3. **等待 5-10 分钟**:
   - 让验证状态稳定
   - 确保 Cookie 完全保存

4. **运行爬虫**:
   ```bash
   python main.py --playwright
   ```

### 方案 3: 混合模式（最佳）

- 使用 CDP 获取电话号码列表
- 使用新浏览器访问详情页

这样可以利用 CDP 的优势，同时避免详情页的验证问题。

## 当前配置

**config.json**:
```json
{
  "scraper": {
    "use_cdp": true,
    "cdp_endpoint": "http://localhost:9222"
  }
}
```

## 快速切换

### 禁用 CDP（推荐用于详情页）

```json
{
  "scraper": {
    "use_cdp": false
  }
}
```

### 启用 CDP（仅用于列表页）

```json
{
  "scraper": {
    "use_cdp": true,
    "cdp_endpoint": "http://localhost:9222"
  }
}
```

## 测试结果

### CDP 测试
```
✓ CDP 连接成功
✓ 获取电话号码列表成功 (20 个号码)
✗ 详情页访问遇到 Cloudflare 验证
```

### 无 CDP 测试
```
✓ 启动新浏览器成功
✓ 获取电话号码列表成功
✓ 详情页访问成功
✓ 数据提取成功
```

## 建议

**对于生产环境使用**:
- 使用 `use_cdp: false`（不使用 CDP）
- 系统会自动启动新浏览器并处理所有验证
- 更稳定可靠

**对于开发测试使用**:
- 可以尝试使用 CDP
- 需要预先在浏览器中验证
- 适合调试和测试

## 相关文件

- `SETUP_CHROME.md` - Chrome CDP 设置指南
- `config.json` - 配置文件
- `test_cdp.py` - CDP 连接测试脚本