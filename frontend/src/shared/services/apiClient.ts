/**
 * apiClient - Centralized HTTP client (Migrated from V2 to v2 path).
 *
 * Features:
 *   - Base URL from env (VITE_API_BASE_URL, default empty = relative path via Vite proxy / same-origin)
 *   - Request interceptor: inject X-Request-ID
 *   - Response interceptor: unwrap {code, data, message} envelope
 *   - Error normalization: throw ApiError with typed code
 *
 * All domain API clients (market-data, factor, strategy, etc.) consume this.
 * Frontend NEVER talks to multiple base URLs.
 */
import axios, { type AxiosInstance, type AxiosRequestConfig, type AxiosResponse, isCancel } from 'axios';

function generateRequestId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export const API_ERROR_CODES = {
  NETWORK: 'NETWORK_ERROR',
  TIMEOUT: 'TIMEOUT',
  UNAUTHORIZED: 'UNAUTHORIZED', // reserved (no auth in v2, but ApiError type is ready)
  NOT_FOUND: 'NOT_FOUND',
  VALIDATION: 'VALIDATION_ERROR',
  EXTERNAL: 'EXTERNAL_SERVICE_ERROR',
  UNKNOWN: 'UNKNOWN_ERROR',
} as const;

export type ApiErrorCode = (typeof API_ERROR_CODES)[keyof typeof API_ERROR_CODES];

export class ApiError extends Error {
  code: ApiErrorCode;
  httpStatus?: number;
  responseData?: unknown;

  constructor(message: string, code: ApiErrorCode, httpStatus?: number, responseData?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.httpStatus = httpStatus;
    this.responseData = responseData;
  }
}

interface ApiEnvelope<T> {
  code: number;
  data: T;
  message: string;
}

class ApiClient {
  private axios: AxiosInstance;

  constructor(baseURL: string = import.meta.env.VITE_API_BASE_URL ?? '') {
    // v2 §2.1 硬约束：所有 API 路径必须是 /api/v1/*。
    // orval 生成的 hook 与手写调用统一使用完整路径（以 /api/v1/ 开头），
    // baseURL 默认为空（相对路径），在开发模式通过 Vite proxy 转发到后端，
    // 在生产模式由 FastAPI 同源提供静态文件和 API，均无需硬编码 host:port。
    const base = baseURL.endsWith('/') ? baseURL.slice(0, -1) : baseURL;
    this.axios = axios.create({
      baseURL: base,
      timeout: 30_000,
      headers: { 'Content-Type': 'application/json' },
    });

    // Request interceptor — inject X-Request-ID
    this.axios.interceptors.request.use((config) => {
      config.headers['X-Request-ID'] = generateRequestId();
      return config;
    });

    // Response interceptor — unwrap envelope + normalize errors
    this.axios.interceptors.response.use(
      (response: AxiosResponse<ApiEnvelope<unknown>>) => {
        const env = response.data;
        if (env && typeof env === 'object' && 'code' in env && 'data' in env) {
          // v2 契约：code===0 表示成功，其他均为错误（不再误判 200）
          if (env.code !== 0) {
            throw new ApiError(env.message || 'API error', API_ERROR_CODES.VALIDATION, response.status, env);
          }
          // Replace response.data with the unwrapped payload
          // @ts-expect-error: replacing AxiosResponse.data after unwrap (envelope is gone)
          response.data = env.data;
        }
        return response;
      },
      (error) => {
        if (isCancel(error) || error?.code === 'ERR_CANCELED' || error?.name === 'CanceledError') {
          throw error;
        }
        if (error.code === 'ECONNABORTED') {
          throw new ApiError('Request timeout', API_ERROR_CODES.TIMEOUT);
        }
        if (!error.response) {
          throw new ApiError(error.message || 'Network error', API_ERROR_CODES.NETWORK);
        }
        const status = error.response.status;
        const env = error.response.data as ApiEnvelope<unknown> | undefined;
        if (env && typeof env === 'object' && 'message' in env) {
          if (status === 404) {
            throw new ApiError(env.message, API_ERROR_CODES.NOT_FOUND, status, env);
          }
          if (status === 422 || status === 400) {
            throw new ApiError(env.message, API_ERROR_CODES.VALIDATION, status, env);
          }
          throw new ApiError(env.message, API_ERROR_CODES.EXTERNAL, status, env);
        }
        throw new ApiError(error.message, API_ERROR_CODES.UNKNOWN, status);
      },
    );
  }

  async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const resp = await this.axios.get<T>(url, config);
    return resp.data;
  }

  async post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const resp = await this.axios.post<T>(url, data, config);
    return resp.data;
  }

  async put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const resp = await this.axios.put<T>(url, data, config);
    return resp.data;
  }

  async delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const resp = await this.axios.delete<T>(url, config);
    return resp.data;
  }

  async patch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const resp = await this.axios.patch<T>(url, data, config);
    return resp.data;
  }
}

export const apiClient = new ApiClient();
export type { ApiEnvelope };
