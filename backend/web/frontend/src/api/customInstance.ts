/**
 * orval 自定义 HTTP 实例
 *
 * 标准 FastAPI + orval 架构下的 mutator。
 * 所有 orval 生成的 React Query Hook 通过此函数发请求。
 *
 * 关键职责：
 * 1. 复用统一 axios 客户端（services/apiClient.ts）
 * 2. 自动解包后端 {code, data, message} 格式（apiClient 响应拦截器）
 * 3. 静态 import，无运行时开销
 *
 * 文档: docs/API架构升级/API_ARCHITECTURE_ANALYSIS.md §2.2.4
 *       docs/API架构升级/SERVICES_TO_ORVAL_MIGRATION.md §4.1
 */

import apiClient from '@/services/apiClient';

/**
 * orval 标准的 mutator 签名
 *
 * 接收:
 *   - url: 请求 URL（相对路径，如 "/api/factor_values"）
 *   - options: RequestInit 对象（method/headers/body/signal 等）
 *
 * 返回:
 *   - Promise<T>：自动解包后的业务数据
 */
export const customInstance = async <T>(
  url: string,
  options?: RequestInit
): Promise<T> => {
  const method = (options?.method || 'GET').toString().toUpperCase();
  const headers = (options?.headers as Record<string, string>) || {};
  const body = options?.body;
  const signal = options?.signal || undefined;

  // 将 RequestInit 转换为 AxiosRequestConfig
  // apiClient 响应拦截器已自动解包 {code, data, message}
  switch (method) {
    case 'GET':
      return (await apiClient.get(url, { headers, signal })) as T;
    case 'POST':
      return (await apiClient.post(url, body, { headers, signal })) as T;
    case 'PUT':
      return (await apiClient.put(url, body, { headers, signal })) as T;
    case 'DELETE':
      // apiClient.delete 签名只接受 (url, config)，将 body 合并到 config.data
      return (await apiClient.delete(url, { headers, signal, data: body } as never)) as T;
    case 'PATCH':
      return (await apiClient.patch(url, body, { headers, signal })) as T;
    default:
      return (await apiClient.get(url, { headers, signal })) as T;
  }
};

export default customInstance;
