/**
 * Axios API client with unified response handling.
 *
 * 核心功能：
 * 1. 自动解包后端统一格式 {code, data, error}
 * 2. 统一错误处理和日志记录
 * 3. 请求/响应拦截器
 *
 * 后端API标准格式：
 * {
 *   code: 0,          // 0=成功，其他=失败
 *   data: {...},       // 业务数据
 *   error?: "..."      // 错误信息（失败时）
 * }
 */

import axios, { type AxiosError, type AxiosRequestConfig, type InternalAxiosRequestConfig } from 'axios';
import type { ApiResponse } from '@/types/api';
import { ApiErrorCode, ErrorMessages, getErrorMessage } from '@/types/errorCodes';

// ===== 配置 =====

const API_TIMEOUT = 30000; // 30秒超时

// 扩展Axios配置以支持自定义元数据
interface ExtendedAxiosRequestConfig extends AxiosRequestConfig {
  _startTime?: number;
}

const instance = axios.create({
  baseURL: '',
  timeout: API_TIMEOUT,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ===== 日志工具 =====

/** 是否启用详细日志（生产环境可关闭） */
const ENABLE_API_LOG = import.meta.env.DEV;

function logRequest(method: string, url: string, config?: AxiosRequestConfig): void {
  if (!ENABLE_API_LOG) return;
  const timestamp = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  console.log(
    `%c[API] ${timestamp} ${method.toUpperCase()} ${url}`,
    'color: #2196F3; font-weight: bold',
    config?.params ? `params=${JSON.stringify(config.params)}` : '',
  );
}

function logResponse(method: string, url: string, duration: number, success: boolean): void {
  if (!ENABLE_API_LOG) return;
  const statusColor = success ? 'color: #4CAF50' : 'color: #F44336';
  const statusText = success ? '✓' : '✗';
  console.log(
    `%c[API] ${statusText} ${method.toUpperCase()} ${url} (${duration}ms)`,
    `${statusColor}; font-weight: bold`,
  );
}

// ===== Request Interceptor =====

instance.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const method = config.method || 'GET';
    logRequest(method, config.url || '', config);

    // 可在此添加：认证token、请求ID、traceId等
    // config.headers['X-Request-ID'] = generateRequestId();

    return config;
  },
  (error: AxiosError) => {
    console.error('[API] Request Error:', error.message);
    return Promise.reject(error);
  },
);

// ===== Response Interceptor (核心：自动解包 + 统一错误处理) =====

instance.interceptors.response.use(
  (response) => {
    const startTime = (response.config as ExtendedAxiosRequestConfig)._startTime || Date.now();
    const duration = Date.now() - startTime;
    const method = response.config.method?.toUpperCase() || 'GET';
    const url = response.config.url || '';

    // 获取实际数据（axios的response.data是HTTP body）
    const body = response.data;

    // 检查是否为统一的API响应格式
    if (body && typeof body === 'object' && 'code' in body) {
      const apiResponse = body as ApiResponse;

      // 记录成功日志
      logResponse(method, url, duration, true);

      // 检查业务状态码
      if (apiResponse.code === 0) {
        // 成功：返回data字段（纯净数据对象）
        return apiResponse.data;
      } else {
        // 业务错误：抛出ApiError（包含标准错误码）
        const errorMessage =
          apiResponse.error ||
          getErrorMessage(apiResponse.code);

        logResponse(method, url, duration, false);
        console.error(
          `[API Business Error] ${method} ${url}`,
          `\n  API Code: ${apiResponse.code} (${getErrorMessage(apiResponse.code)})`,
          `\n  Message: ${errorMessage}`
        );

        const error = new Error(errorMessage) as Error & {
          statusCode?: number;
          apiCode: number;
          isApiError: boolean;
          isBusinessError: boolean;
        };
        error.apiCode = apiResponse.code;
        error.isApiError = true;
        error.isBusinessError = true; // 标记为业务错误（非HTTP错误）
        return Promise.reject(error);
      }
    }

    // 非标准格式（如静态文件等）：直接返回数据
    logResponse(method, url, duration, true);
    return body;
  },

  (error: AxiosError<{ error?: string; message?: string; code?: number }>) => {
    const method = error.config?.method?.toUpperCase() || 'UNKNOWN';
    const url = error.config?.url || 'unknown';

    // 构建错误信息
    let errorMessage: string;
    let statusCode: number = 0;
    let apiCode: number = -1;

    if (error.response) {
      // 服务器返回了响应（4xx/5xx）
      statusCode = error.response.status;
      const responseData = error.response.data;

      // 尝试从统一格式中提取错误信息
      if (responseData && typeof responseData === 'object') {
        errorMessage =
          responseData.error ||
          responseData.message ||
          `HTTP ${statusCode}`;
        apiCode = responseData.code ?? -1;
      } else {
        errorMessage = `HTTP ${statusCode}: ${error.message}`;
      }
    } else if (error.request) {
      // 请求已发出但无响应（网络错误）
      statusCode = 0;
      errorMessage = '网络连接失败，请检查网络或服务器状态';
      apiCode = -1;
    } else {
      // 请求配置错误
      errorMessage = error.message || '请求配置错误';
      apiCode = -1;
    }

    // 统一日志格式（包含可读的错误描述）
    console.error(
      `[API Error] ${method} ${url}`,
      `\n  HTTP Status: ${statusCode || 'N/A'}`,
      `\n  API Code: ${apiCode} (${getErrorMessage(apiCode)})`,
      `\n  Message: ${errorMessage}`
    );

    // 创建标准化的错误对象
    const apiError = new Error(errorMessage) as Error & {
      statusCode: number;
      apiCode: number;
      isApiError: boolean;
    };
    apiError.statusCode = statusCode;
    apiError.apiCode = apiCode;
    apiError.isApiError = true;

    return Promise.reject(apiError);
  },
);

// ===== 请求时间戳插件 =====

// 在request interceptor中记录开始时间
instance.interceptors.request.use((config) => {
  (config as ExtendedAxiosRequestConfig)._startTime = Date.now();
  return config;
});

/**
 * Typed API client.
 *
 * 使用说明：
 * - 所有方法自动解包后端 {code, data, error} 格式
 * - 返回值直接是 data 字段的内容（类型 T）
 * - 错误会自动转换为标准 Error 对象，包含 apiCode 属性
 *
 * @example
 * // 后端返回: {code: 0, data: {name: "test", price: 100}}
 * const data = await apiClient.get<StockInfo>('/api/stocks/002475');
 * console.log(data.name);  // 直接访问，无需 .data.data
 */
const apiClient = {
  get: <T>(url: string, config?: AxiosRequestConfig): Promise<T> =>
    instance.get(url, config) as unknown as Promise<T>,

  post: <T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> =>
    instance.post(url, data, config) as unknown as Promise<T>,

  put: <T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> =>
    instance.put(url, data, config) as unknown as Promise<T>,

  delete: <T>(url: string, config?: AxiosRequestConfig): Promise<T> =>
    instance.delete(url, config) as unknown as Promise<T>,

  patch: <T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> =>
    instance.patch(url, data, config) as unknown as Promise<T>,
};

export default apiClient;

// ===== 导出类型供其他模块使用 =====
export type { ApiResponse, ApiErrorCode };
