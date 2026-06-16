/**
 * 统一 API 响应类型系统
 *
 * 设计原则：
 * 1. 后端所有 API 统一返回 {code: number, data: T, message?: string}
 * 2. 前端 apiClient 拦截器自动解包 data 字段
 * 3. code === 0 表示成功，其他值表示失败
 * 4. 成功和错误都用 message 字段传递信息
 *
 * 错误码值必须与后端 backend/web/api/api_utils.py 完全一致。
 */

import { ApiErrorCode } from './errorCodes';

// ===== 基础类型 =====

export interface ApiResponse<T = unknown> {
  /** 0=成功，其他=失败 */
  code: number;
  /** 业务数据（code=0 时有值） */
  data: T;
  /** 信息（成功/错误都用此字段） */
  message?: string;
}

export interface PaginatedResponse<T> extends ApiResponse<T[]> {
  pagination?: {
    page: number;
    pageSize: number;
    total: number;
    totalPages: number;
  };
}

// ===== 业务错误类 =====

export class ApiError extends Error {
  public readonly code: number;
  public readonly httpStatus?: number;

  constructor(code: number, message: string, httpStatus?: number) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.httpStatus = httpStatus;
  }

  /** 是否为业务错误（非 HTTP 错误） */
  get isBusinessError(): boolean {
    return !this.httpStatus;
  }

  /** 业务错误 code 分类 */
  get category(): 'success' | 'system' | 'param' | 'business' | 'auth' | 'external' {
    if (this.code === ApiErrorCode.SUCCESS) return 'success';
    if (this.code < 2000) return 'system';
    if (this.code < 3000) return 'param';
    if (this.code < 5000) return 'business';
    if (this.code < 6000) return 'auth';
    return 'external';
  }
}
