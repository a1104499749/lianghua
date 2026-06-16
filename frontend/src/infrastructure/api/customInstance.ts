/**
 * orval custom HTTP instance (mutator)
 *
 * 职责：
 * 1. 复用统一 axios 客户端 (shared/services/apiClient.ts)
 * 2. 间接获得 {code, data, message} 自动解包（apiClient 响应拦截器）
 * 3. 转换 RequestInit → AxiosRequestConfig
 *
 * V3 §4.3.3: 前后端契约统一。orval 生成的 hook 全都走这个函数。
 *
 * 文档参考 V2: docs/API架构升级/SERVICES_TO_ORVAL_MIGRATION.md §4.1
 */

import { apiClient } from '@shared/services/apiClient';

/**
 * orval 标准的 mutator 签名
 *
 * @param url 相对路径（已被 Vite proxy 转发到后端 5023）
 * @param options RequestInit 风格（method/headers/body/signal）
 * @returns Promise<T> 自动解包后的业务数据
 */
export const customInstance = async <T>(
  url: string,
  options?: RequestInit
): Promise<T> => {
  const method = (options?.method || 'GET').toString().toUpperCase();
  const headers = (options?.headers as Record<string, string>) || {};
  const body = options?.body;
  const signal = options?.signal || undefined;

  switch (method) {
    case 'GET':
      return (await apiClient.get(url, { headers, signal })) as T;
    case 'POST':
      return (await apiClient.post(url, body, { headers, signal })) as T;
    case 'PUT':
      return (await apiClient.put(url, body, { headers, signal })) as T;
    case 'DELETE':
      return (await apiClient.delete(url, { headers, signal, data: body } as never)) as T;
    case 'PATCH':
      return (await apiClient.patch(url, body, { headers, signal })) as T;
    default:
      return (await apiClient.get(url, { headers, signal })) as T;
  }
};

export default customInstance;
