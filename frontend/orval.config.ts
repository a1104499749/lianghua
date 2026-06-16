import { defineConfig } from 'orval';

/**
 * orval 配置
 *
 * 从 FastAPI 自动生成的 openapi-spec.json 读取 API 定义，
 * 生成 TypeScript 类型 + React Query Hooks。
 *
 * 使用流程:
 *   1. 导出 OpenAPI: cd i:/Project/lianghuaV2 && python start.py --dev  (自动导出)
 *      或手动: python scripts/export_openapi.py
 *   2. 运行 orval: pnpm run orval
 *   3. 在组件中使用: import { useGetApiStatsCodeGet } from '@infrastructure/api/generated';
 *
 * 单一真相源: backend FastAPI app → OpenAPI spec → TS client.
 * 不写手写 axios 调用（V3 §4.3.3 + ADR-005）。
 */
export default defineConfig({
  lianghua: {
    input: {
      target: './openapi-spec.json',
    },
    output: {
      mode: 'split',
      client: 'react-query',
      target: 'src/infrastructure/api/generated',
      prettier: true,
      override: {
        mutator: {
          path: 'src/infrastructure/api/customInstance.ts',
          name: 'customInstance',
        },
        query: {
          useQuery: true,
          useInfinite: false,
          signal: true,
        },
      },
    },
  },
});
