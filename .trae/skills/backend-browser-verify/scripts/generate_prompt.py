#!/usr/bin/env python3
"""
后端浏览器验证 - 场景模板生成器

根据选择的场景，生成可直接复制给 browser_use 子代理的指令模板。

用法:
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --list
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene smoke
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene white-screen
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene experience
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene error-page
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene regression
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --scene api-check --api factors/list
    python .trae/skills/backend-browser-verify/scripts/generate_prompt.py --base-url http://127.0.0.1:5023
"""

import sys
from typing import Dict


SCENES: Dict[str, Dict] = {
    "smoke": {
        "name": "冒烟验证",
        "description": "后端启动后快速验证 Swagger UI 和核心接口",
        "prompt": """
使用 browser_use 子代理执行后端冒烟验证：

## 目标
快速验证后端服务在浏览器中的基本体验

## 验证地址
- Swagger UI: {base_url}/docs
- 健康检查: {base_url}/api/v1/meta/health

## 验证步骤
1. 打开 Swagger UI 页面，等待加载完成
2. 截图首屏，分析页面是否正常加载
3. 检查页面标题是否包含 "FastAPI" 或 "Swagger UI"
4. 执行 JavaScript 收集控制台错误：
   - 收集所有 console.error 和 console.warn
   - 检查是否有资源加载失败
5. 展开 "meta" 分组
6. 点击 GET /meta/health 的 "Try it out"，再点击 "Execute"
7. 验证响应中 code=0
8. 截取接口响应截图
9. 打开 {base_url}/openapi.json，验证 schema 可访问

## 输出要求
返回验证结果汇总，包含：
- 冒烟结果：通过 / 失败
- 每项验证的状态
- 控制台错误列表（如有）
- 截图说明
- 总体评价
""".strip(),
    },
    "white-screen": {
        "name": "白屏排查",
        "description": "排查 Swagger UI 白屏或加载异常问题",
        "prompt": """
使用 browser_use 子代理排查 Swagger UI 白屏问题：

## 目标
定位 Swagger UI 无法正常显示的原因

## 验证地址
- Swagger UI: {base_url}/docs
- OpenAPI JSON: {base_url}/openapi.json

## 排查步骤
1. 打开 {base_url}/docs
2. 等待 3 秒，截图当前页面
3. 分析截图：页面是白屏吗？有没有任何内容？
4. 执行 JavaScript 收集诊断信息：
   - 收集所有 console.error 和 console.warn
   - 使用 performance.getEntries() 检查哪些资源加载失败
   - 检查 document.readyState
   - 检查页面 HTML body 内容是否为空
5. 尝试刷新页面，再次截图
6. 打开 {base_url}/openapi.json，验证 schema 是否能正常返回
7. 如果 schema 正常，尝试访问 {base_url}/redoc 看是否能加载

## 输出要求
输出排查报告，包含：
- 白屏原因判断
- 控制台错误列表
- 网络请求失败列表
- OpenAPI JSON 状态
- 修复建议
""".strip(),
    },
    "experience": {
        "name": "体验巡检",
        "description": "完整的页面体验巡检，类似测试工程师走查",
        "prompt": """
使用 browser_use 子代理执行后端体验巡检：

## 巡检范围
- Swagger UI: {base_url}/docs
- ReDoc: {base_url}/redoc

## 巡检项

### 1. Swagger UI 首屏体验
- 打开页面，截图首屏
- 评估加载速度（快/中/慢）
- 检查布局是否正常
- 检查左侧分组列表是否显示完整
- 收集控制台错误和警告

### 2. 交互体验
- 展开 "meta" 分组
- 点击 GET /meta/health 的 "Try it out"
- 点击 "Execute" 执行
- 验证响应是否正常显示（code=0）
- 响应格式是否清晰可读
- 截图响应结果

### 3. 滚动浏览
- 向下滚动页面到底部
- 检查有没有元素重叠、排版错乱
- 滚动是否流畅
- 截取底部页面

### 4. ReDoc 页面
- 打开 {base_url}/redoc
- 等待加载完成，截图首屏
- 检查页面是否正常渲染
- 左侧导航是否正常显示

### 5. 错误页面
- 访问 {base_url}/api/v1/nonexistent
- 截图 404 页面
- 检查错误信息是否清晰

## 输出要求
输出体验巡检报告，包含：
- 总体评分（1-10分）
- 每项巡检的通过/失败状态
- 问题列表（严重/一般/轻微）
- 控制台错误列表
- 改进建议
""".strip(),
    },
    "error-page": {
        "name": "错误体验验证",
        "description": "验证错误响应的用户体验是否友好",
        "prompt": """
使用 browser_use 子代理验证错误响应体验：

## 验证地址
- Swagger UI: {base_url}/docs

## 验证项

### 1. 404 错误页面
- 访问 {base_url}/api/v1/nonexistent/path
- 截图错误页面
- 分析：错误信息清晰吗？状态码正确吗？
- 响应格式是否为 {{code, data, message}}

### 2. 405 方法不允许
- 在页面执行 JavaScript：
  fetch('{base_url}/api/v1/meta/health', {{ method: 'POST' }})
- 检查响应状态码是否为 405
- 响应格式是否统一

### 3. 参数错误
- 在 Swagger UI 中找到一个需要参数的 GET 接口
- 故意不传必填参数
- 点击 Execute
- 截图错误响应
- 分析：错误提示是否友好？是否告诉用户缺什么参数？

### 4. 统一响应格式验证
- 验证所有错误响应都包含 code、data、message 三个字段
- 验证错误码是否有意义

## 输出要求
输出错误体验评估报告，包含：
- 各项错误的状态码和格式
- 错误信息友好度评价
- 统一格式合规性
- 改进建议
""".strip(),
    },
    "regression": {
        "name": "回归截图",
        "description": "截取当前页面状态，用于后续回归对比",
        "prompt": """
使用 browser_use 子代理截取后端页面状态，用于回归对比：

## 截图清单

### 1. Swagger UI 完整页面
- 打开 {base_url}/docs
- 等待完全加载
- 截取整页截图（full_page）

### 2. 各分组展开状态
- 展开 "meta" 分组，截图
- 展开 "factors" 分组，截图
- 展开 "market_data" 分组，截图

### 3. 接口调用示例
- 点击 GET /meta/health 的 "Try it out"
- 点击 "Execute"
- 等待响应返回，截图

### 4. ReDoc 页面
- 打开 {base_url}/redoc
- 截取整页截图

### 5. OpenAPI JSON
- 打开 {base_url}/openapi.json
- 确认可正常访问

## 输出要求
输出截图清单，包含：
- 每张截图的文件名和说明
- 每页的加载状态
- 异常情况记录
- 总截图数量
""".strip(),
    },
    "api-check": {
        "name": "指定接口验证",
        "description": "验证某个特定接口在 Swagger UI 中的体验",
        "prompt": """
使用 browser_use 子代理验证指定接口的体验：

## 目标接口
- 接口路径: {api_path}
- 所在分组: 根据路径自动判断

## 验证步骤
1. 打开 {base_url}/docs
2. 在页面中找到对应接口（根据路径定位）
3. 截图该接口在列表中的显示
4. 展开接口详情，检查：
   - 参数说明是否完整
   - 请求体示例是否正确（如果是 POST/PUT）
   - 响应示例是否清晰
5. 点击 "Try it out"
6. 填入测试参数（使用默认值或示例值）
7. 点击 "Execute" 执行
8. 检查响应：
   - 状态码是否正常
   - 响应格式是否为 {{code, data, message}}
   - data 字段结构是否符合预期
9. 截图响应结果

## 输出要求
输出接口验证报告，包含：
- 接口文档完整性评价
- 参数说明清晰度
- 接口调用是否成功
- 响应格式正确性
- 截图说明
- 问题和建议
""".strip(),
    },
}


def list_scenes() -> None:
    """列出所有可用场景"""
    print("\n可用场景：")
    print("-" * 60)
    for key, scene in SCENES.items():
        print(f"  {key:<15} {scene['name']:<10} - {scene['description']}")
    print("-" * 60)
    print()


def generate_prompt(scene: str, base_url: str, api_path: str = "") -> str:
    """生成指定场景的提示词"""
    if scene not in SCENES:
        print(f"错误：未知场景 '{scene}'")
        print(f"可用场景：{', '.join(SCENES.keys())}")
        sys.exit(1)

    template = SCENES[scene]["prompt"]

    # 替换变量
    prompt = template.replace("{base_url}", base_url)

    if api_path:
        # 确保 api_path 格式正确
        clean_path = api_path.lstrip("/")
        prompt = prompt.replace("{api_path}", clean_path)

    return prompt


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="后端浏览器验证 - 场景模板生成器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出所有可用场景",
    )
    parser.add_argument(
        "--scene",
        default="smoke",
        help="选择场景（默认: smoke）",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5023",
        help="后端基础 URL（默认: http://127.0.0.1:5023）",
    )
    parser.add_argument(
        "--api",
        default="factors/list",
        help="api-check 场景下的接口路径（默认: factors/list）",
    )
    parser.add_argument(
        "--copy",
        action="store_true",
        help="（提示）将输出复制到剪贴板使用",
    )

    args = parser.parse_args()

    if args.list:
        list_scenes()
        return

    prompt = generate_prompt(args.scene, args.base_url, args.api)

    scene_info = SCENES[args.scene]
    width = 60

    print()
    print("=" * width)
    print(f"  场景: {scene_info['name']}")
    print(f"  说明: {scene_info['description']}")
    print(f"  地址: {args.base_url}")
    print("=" * width)
    print()
    print(prompt)
    print()
    print("=" * width)
    if args.copy:
        print("  提示: 复制上方内容，发送给 AI 即可执行验证")
    else:
        print("  提示: 使用 --copy 查看复制提示")
    print("=" * width)
    print()


if __name__ == "__main__":
    main()
