/**
 * 统一API响应类型系统
 *
 * 设计原则：
 * 1. 后端所有API统一返回格式: {code: number, data: T, message?: string}
 * 2. 前端apiClient自动解包data字段
 * 3. code === 0 表示成功，其他值表示失败
 * 4. 成功和错误都用 message 字段传递信息
 */

// ===== 基础类型定义 =====

/**
 * 后端标准API响应格式
 * 所有API必须遵循此格式
 */
export interface ApiResponse<T = unknown> {
  /** 状态码：0=成功，其他=失败 */
  code: number;
  /** 业务数据（仅code=0时有值）*/
  data: T;
  /** 信息（成功/错误都用此字段传递）*/
  message?: string;
}

/**
 * 分页响应（扩展基础格式）
 */
export interface PaginatedResponse<T> extends ApiResponse<T[]> {
  /** 分页元数据 */
  pagination?: {
    page: number;
    pageSize: number;
    total: number;
    totalPages: number;
  };
}

// ===== 错误类型定义 =====

/**
 * API业务错误类
 * 用于包装后端返回的业务错误
 */
export class ApiError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly apiCode: number,
    message: string,
    public readonly url?: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }

  /**
   * 判断是否为特定类型的API错误
   */
  isApiError(code: number): boolean {
    return this.apiCode === code;
  }

  /**
   * 是否为网络错误
   */
  get isNetworkError(): boolean {
    return this.statusCode === 0;
  }

  /**
   * 是否为服务端错误 (5xx)
   */
  get isServerError(): boolean {
    return this.statusCode >= 500 && this.statusCode < 600;
  }

  /**
   * 是否为客户端错误 (4xx)
   */
  get isClientError(): boolean {
    return this.statusCode >= 400 && this.statusCode < 500;
  }
}

/**
 * API错误码枚举（与后端保持一致）
 */
export enum ApiErrorCode {
  /** 成功 */
  SUCCESS = 0,
  /** 通用错误 */
  UNKNOWN = -1,
  /** 参数错误 */
  INVALID_PARAMS = -2,
  /** 未找到数据 */
  NOT_FOUND = -3,
  /** 未授权 */
  UNAUTHORIZED = -401,
  /** 权限不足 */
  FORBIDDEN = -403,
  /** 数据验证失败 */
  VALIDATION_ERROR = -422,
  /** 服务器内部错误 */
  INTERNAL_ERROR = -500,
}

// ===== 工具类型 =====

/**
 * 提取API响应中的数据类型
 * 用法：type StatsData = ExtractData<ApiResponse<StatsResponse>>
 */
export type ExtractData<T extends ApiResponse> = T['data'];

/**
 * 创建成功的API响应（用于mock或测试）
 */
export function createSuccessResponse<T>(data: T): ApiResponse<T> {
  return {
    code: ApiErrorCode.SUCCESS,
    data,
  };
}

/**
 * 创建失败的API响应（用于mock或测试）
 */
export function createErrorResponse<T = never>(
  errorCode: ApiErrorCode,
  message: string,
): ApiResponse<T> {
  return {
    code: errorCode,
    data: null as T,
    message,
  };
}
