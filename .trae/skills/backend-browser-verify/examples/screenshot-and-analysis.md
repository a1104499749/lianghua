# 截图与 AI 体验分析示例

本文档展示如何使用 backend-browser-verify 技能的截图、日志获取和 AI 分析能力。

---

## 场景一：Swagger UI 白屏排查

**问题描述**：后端启动了，但打开 Swagger UI 是空白页，不知道什么问题。

**调用指令**：

```
使用 browser_use 子代理排查 Swagger UI 白屏问题：

1. 打开 http://127.0.0.1:5023/docs
2. 等待 3 秒，截图当前页面
3. 分析截图：页面是白屏吗？有没有任何内容？
4. 执行 JavaScript 收集控制台错误：
   - 重写 console.error 和 console.warn 收集到 window.__errors 数组
   - 遍历 performance.getEntries() 检查哪些资源加载失败
   - 返回所有错误信息和失败的资源
5. 尝试刷新页面，再次截图
6. 打开 /openapi.json 看看 schema 是否能正常返回
7. 输出排查报告：
   - 白屏原因判断
   - 控制台错误列表
   - 网络请求失败列表
   - 修复建议
```

**预期输出示例**：

```
🔍 Swagger UI 白屏排查报告

📸 截图分析：
- 页面完全空白，没有任何可见内容
- 浏览器标签页标题显示 "FastAPI - Swagger UI"
- 没有错误提示或弹窗

📋 控制台错误：
1. ❌ TypeError: Cannot read property 'urls' of undefined
   at https://cdn.jsdelivr.net/npm/swagger-ui-dist/swagger-ui-bundle.js:2:12345
2. ⚠️ Failed to load resource: the server responded with a status of 404
   at http://127.0.0.1:5023/openapi.json

🌐 网络请求失败：
- GET /openapi.json → 404 Not Found

💡 原因判断：
OpenAPI JSON 接口返回 404，导致 Swagger UI 无法加载配置，渲染空白页。

🔧 修复建议：
1. 检查 main.py 中是否正确配置了 OpenAPI
2. 确认路由前缀 /api/v1/ 没有影响到 /openapi.json
3. 检查 create_app() 中是否设置了 openapi_url 参数
```

---

## 场景二：体验巡检（截图 + AI 分析）

**问题描述**：每次发布前，想让 AI 像测试工程师一样巡检一遍后端页面体验。

**调用指令**：

```
使用 browser_use 子代理执行后端体验巡检：

## 巡检范围
- Swagger UI: http://127.0.0.1:5023/docs
- ReDoc: http://127.0.0.1:5023/redoc

## 巡检项

### 1. Swagger UI 首屏体验
- 打开页面，截图首屏
- 评估加载速度（快/中/慢）
- 检查布局是否正常
- 检查左侧分组列表是否显示完整
- 有没有 JS 报错

### 2. 交互体验
- 展开 "meta" 分组
- 点击 GET /meta/health 的 "Try it out"
- 点击 "Execute" 执行
- 验证响应是否正常显示（code=0）
- 响应格式是否清晰可读

### 3. 滚动浏览
- 向下滚动页面，查看整体布局
- 有没有元素重叠、排版错乱
- 滚动是否流畅

### 4. ReDoc 页面
- 打开 /redoc
- 截图首屏
- 检查页面是否正常渲染
- 左侧导航是否正常

### 5. 控制台检查
- 收集所有 console.error 和 console.warn
- 记录网络请求失败情况

## 输出要求
输出一份体验巡检报告，包含：
- 总体评分（1-10分）
- 每项巡检的通过/失败状态
- 截图说明
- 问题列表（严重/一般/轻微）
- 改进建议
```

---

## 场景三：特定接口体验验证

**问题描述**：改了某个接口，想验证 Swagger UI 上这个接口的文档和调试是否正常。

**调用指令**：

```
使用 browser_use 子代理验证因子计算接口的体验：

1. 打开 http://127.0.0.1:5023/docs
2. 找到并展开 "factors" 分组
3. 截图 factors 分组下所有接口列表
4. 检查 POST /factors/evaluate 接口：
   - 参数说明是否完整
   - 请求体示例是否正确
   - 点击 "Try it out" 能否正常展开
5. 执行一次测试调用（用默认参数）
6. 检查响应：
   - 状态码是否 200
   - 响应格式是否为 {code, data, message}
   - data 字段结构是否正确
7. 截图响应结果
8. 输出验证结论
```

---

## 场景四：错误页面体验验证

**问题描述**：想验证错误处理的用户体验是否友好。

**调用指令**：

```
使用 browser_use 子代理验证错误响应体验：

1. 打开 http://127.0.0.1:5023/docs
2. 测试一个不存在的接口：
   - 在浏览器地址栏访问 http://127.0.0.1:5023/api/v1/nonexistent
   - 截图错误页面
   - 分析：错误信息清晰吗？用户知道出了什么问题吗？
3. 测试参数错误：
   - 找到一个需要参数的 GET 接口
   - 故意不传必填参数
   - 点击 Execute
   - 截图错误响应
   - 分析：错误提示是否友好？是否告诉用户缺什么参数？
4. 执行 JavaScript 验证：
   - fetch('/api/v1/meta/health', { method: 'POST' })
   - 查看 405 Method Not Allowed 的响应格式
   - 是否统一为 {code, data, message} 格式
5. 输出错误体验评估报告
```

---

## 场景五：截图对比（回归验证）

**问题描述**：重构前后，想对比 Swagger UI 是否有视觉变化。

**调用指令**：

```
使用 browser_use 子代理截取当前 Swagger UI 状态，用于后续回归对比：

1. 打开 http://127.0.0.1:5023/docs
2. 等待页面完全加载
3. 截取整页截图（full_page）
4. 展开 "meta" 分组，截取分组展开状态
5. 点击 GET /meta/health 的 "Try it out"，再点击 "Execute"
6. 截取接口响应状态
7. 所有截图保存到指定目录
8. 输出截图清单和说明
```

**截图清单输出示例**：

```
📸 Swagger UI 回归验证截图清单

1. swagger-full-page.png
   说明：Swagger UI 完整页面
   状态：✅ 正常

2. meta-group-expanded.png
   说明：meta 分组展开状态
   包含接口：GET /meta/health, GET /meta/info 等
   状态：✅ 正常

3. health-api-response.png
   说明：健康检查接口响应
   响应状态：200 OK
   响应格式：{code: 0, data: {status: "ok"}, message: "success"}
   状态：✅ 正常

共 3 张截图，全部正常。
```

---

## 获取控制台日志的 JavaScript 片段

在 browser_use 子代理中可以执行以下 JS 来收集日志：

```javascript
// 收集所有 console 错误和警告
(function() {
    var logs = { errors: [], warnings: [], infos: [] };
    
    // 拦截 console 方法
    var origError = console.error;
    var origWarn = console.warn;
    var origInfo = console.info;
    
    console.error = function() {
        logs.errors.push(Array.from(arguments).map(String).join(' '));
        origError.apply(console, arguments);
    };
    
    console.warn = function() {
        logs.warnings.push(Array.from(arguments).map(String).join(' '));
        origWarn.apply(console, arguments);
    };
    
    console.info = function() {
        logs.infos.push(Array.from(arguments).map(String).join(' '));
        origInfo.apply(console, arguments);
    };
    
    window.__collectLogs = function() {
        return JSON.stringify(logs, null, 2);
    };
    
    return 'Console logger installed. Call window.__collectLogs() to get logs.';
})();
```

```javascript
// 获取网络请求失败列表
(function() {
    var failures = [];
    var entries = performance.getEntriesByType('resource');
    
    entries.forEach(function(entry) {
        if (entry.responseStatus && entry.responseStatus >= 400) {
            failures.push({
                url: entry.name,
                status: entry.responseStatus,
                type: entry.initiatorType,
                duration: entry.duration.toFixed(0) + 'ms'
            });
        }
    });
    
    return JSON.stringify({
        total: entries.length,
        failures: failures.length,
        failedRequests: failures
    }, null, 2);
})();
```

```javascript
// 获取页面性能指标
(function() {
    var timing = performance.timing;
    var navStart = timing.navigationStart;
    
    return JSON.stringify({
        domReady: (timing.domContentLoadedEventEnd - navStart) + 'ms',
        loadComplete: (timing.loadEventEnd - navStart) + 'ms',
        responseTime: (timing.responseEnd - timing.requestStart) + 'ms',
        domParse: (timing.domInteractive - timing.responseEnd) + 'ms'
    }, null, 2);
})();
```

---

## 最佳实践

### 1. 先快后慢
先用 `quick_check.py` 快速检测服务是否可用，再调用 browser_use 做浏览器验证。

### 2. 明确指令
给 browser_use 子代理的指令越具体，结果越准确。避免模糊描述如"帮我看看页面"。

### 3. 分步验证
复杂验证拆成多步，每步验证一个点，便于定位问题。

### 4. 截图 + 描述
截图后要求 AI 描述看到了什么，而不只是说"正常"或"不正常"。

### 5. 错误时多收集信息
发现问题时，要求同时收集：截图 + 控制台日志 + 网络请求失败列表。
