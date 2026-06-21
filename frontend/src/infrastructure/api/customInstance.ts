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
 *
 * === orval 版本兼容（2026-06-16）===
 * - orval 7.10.0 (本项目锁版本):  调用签名 `mutator(input)` —— input 是
 *   `{url, method, headers, data, params, signal}` 单对象
 * - orval 8.x:                       调用签名 `mutator(url, options)` —— 形参
 *   为 (string, RequestInit)
 * 本文件同时支持两种签名，根据入参类型自动路由，确保升级 orval 8 时无破坏性变更。
 */

import { apiClient } from '@shared/services/apiClient';

/**
 * 内部统一调用：把任意入参规范化为 (url, axiosConfig) 并委托给 apiClient
 */
async function dispatch<T>(
  url: string,
  method: string,
  headers: Record<string, string>,
  body: unknown,
  params: Record<string, unknown> | undefined,
  signal: AbortSignal | undefined,
): Promise<T> {
  const m = method.toUpperCase();
  switch (m) {
    case 'GET':
      return (await apiClient.get(url, { params, headers, signal })) as T;
    case 'POST':
      return (await apiClient.post(url, body, { params, headers, signal })) as T;
    case 'PUT':
      return (await apiClient.put(url, body, { params, headers, signal })) as T;
    case 'DELETE':
      return (await apiClient.delete(url, { params, headers, signal, data: body } as never)) as T;
    case 'PATCH':
      return (await apiClient.patch(url, body, { params, headers, signal })) as T;
    default:
      return (await apiClient.get(url, { params, headers, signal })) as T;
  }
}

/**
 * orval mutator —— 支持 orval 7 (单对象) 与 orval 8 (两参数) 两种调用形式。
 */
export const customInstance = async <T>(
  // orval 7: 1 个对象参数; orval 8: 第 1 个是 url 字符串
  urlOrInput:
    | string
    | {
        url: string;
        method: string;
        headers?: Record<string, string>;
        data?: unknown;
        params?: Record<string, unknown>;
        signal?: AbortSignal;
      },
  options?: RequestInit,
): Promise<T> => {
  // orval 8 调用形式：customInstance(url, options)
  if (typeof urlOrInput === 'string') {
    const headers = (options?.headers as Record<string, string>) || {};
    return dispatch<T>(
      urlOrInput,
      (options?.method || 'GET').toString().toUpperCase(),
      headers,
      options?.body,
      undefined, // orval 8 路径下 params 通常由 url 承载，暂无需要
      options?.signal || undefined,
    );
  }

  // orval 7 调用形式：customInstance({url, method, headers, data, params, signal})
  const input = urlOrInput;
  return dispatch<T>(
    input.url,
    (input.method || 'GET').toString().toUpperCase(),
    input.headers || {},
    input.data,
    input.params,
    input.signal,
  );
};

export default customInstance;
