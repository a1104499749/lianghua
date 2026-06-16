/**
 * orval 配置
 *
 * 从 FastAPI 自动生成的 openapi-spec.json 读取 API 定义，
 * 生成 TypeScript 类型 + React Query Hooks。
 *
 * 使用流程:
 *   1. 导出 OpenAPI: cd i:/Project/lianghua && python scripts/export_openapi.py
 *   2. 运行 orval:    cd backend/web/frontend && npx orval
 *   3. 在组件中使用:  import { useGetApiStatsCodeGet, ... } from '@/api/generated';
 *
 * 文档: docs/API架构升级/API_ARCHITECTURE_ANALYSIS.md §7.2.1
 */
import { defineConfig } from 'orval';

export default defineConfig({
  lianghua: {
    // 输入：FastAPI 生成的 OpenAPI 规范（项目内导出）
    input: {
      target: './openapi-spec.json',
    },

    // 输出：TypeScript 类型 + React Query Hooks
    output: {
      target: 'src/api/generated.ts',
      client: 'react-query',
      mode: 'split',  // 按 tag 拆分文件
      prettier: true,
      // 关闭 clean 以避免清理 customInstance.ts 等手动维护的文件

      // 关键：自定义 HTTP 实例，复用现有 apiClient（保留 {code, data, message} 解包）
      override: {
        mutator: {
          path: 'src/api/customInstance.ts',
          name: 'customInstance',
        },
      },
    },
  },
});
