/**
 * 统一API响应类型系统
 *
 * 设计原则：
 * 1. 后端所有API统一返回格式: {code: number, data: T, message?: string}
 * 2. 前端apiClient自动解包data字段
 * 3. code === 0 表示成功，其他值表示失败
 * 4. 成功和错误都用 message 字段传递信息
 *
 * ⚠️ 错误码值必须与后端 backend/web/api/api_utils.py 完全一致
 *    （迁移到 FastAPI 后保持不变，源：backend_fastapi/middleware/response.py）
 *    参考: docs/API架构升级/API_ARCHITECTURE_ANALYSIS.md §1.1 问题 1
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
 *
 * 分段规则（同步 backend/web/api/api_utils.py::ApiErrorCode）:
 *   - 0    : 成功
 *   - -1   : 未知错误
 *   - 1xxx : 系统级错误
 *   - 2xxx : 参数/验证错误
 *   - 3xxx : 数据不存在
 *   - 4xxx : 业务逻辑错误
 *   - 5xxx : 权限/认证错误
 *   - 6xxx : 外部服务错误
 */
export enum ApiErrorCode {
  // ===== 成功 =====
  SUCCESS = 0,

  // ===== 系统级错误 (1xxx) =====
  UNKNOWN = -1,
  INTERNAL_ERROR = 1001,
  SERVICE_UNAVAILABLE = 1002,
  TIMEOUT = 1003,
  DATABASE_ERROR = 1004,
  CACHE_ERROR = 1005,

  // ===== 参数/验证错误 (2xxx) =====
  INVALID_PARAMS = 2001,
  VALIDATION_ERROR = 2002,
  INVALID_STOCK_CODE = 2003,
  INVALID_DATE_RANGE = 2004,
  INVALID_KLINE_TYPE = 2005,
  MISSING_REQUIRED_FIELD = 2006,
  PARAM_TYPE_ERROR = 2007,

  // ===== 数据不存在 (3xxx) =====
  NOT_FOUND = 3001,
  STOCK_NOT_FOUND = 3002,
  DATA_NOT_FOUND = 3003,
  KLINE_DATA_EMPTY = 3004,
  STATS_NOT_COMPUTED = 3005,
  RULE_NOT_FOUND = 3006,
  ANNOTATION_NOT_FOUND = 3007,

  // ===== 业务逻辑错误 (4xxx) =====
  BUSINESS_ERROR = 4001,
  TASK_ALREADY_RUNNING = 4002,
  TASK_NOT_RUNNING = 4003,
  CALCULATION_FAILED = 4004,
  INSUFFICIENT_DATA = 4005,
  DUPLICATE_RESOURCE = 4006,
  OPERATION_FAILED = 4007,

  // ===== 权限/认证错误 (5xxx) =====
  UNAUTHORIZED = 5001,
  FORBIDDEN = 5002,
  RATE_LIMITED = 5003,

  // ===== 外部服务错误 (6xxx) =====
  FUTU_API_ERROR = 6001,
  NETWORK_ERROR = 6002,
  EXTERNAL_SERVICE_ERROR = 6003,
}

/**
 * 错误码 → 中文描述（与后端 ERROR_MESSAGES 保持一致）
 * 单一来源：避免前后端文案漂移
 */
export const ERROR_MESSAGES: Record<number, string> = {
  [ApiErrorCode.SUCCESS]: '成功',

  // 系统级错误
  [ApiErrorCode.UNKNOWN]: '未知错误',
  [ApiErrorCode.INTERNAL_ERROR]: '服务器内部错误',
  [ApiErrorCode.SERVICE_UNAVAILABLE]: '服务暂不可用',
  [ApiErrorCode.TIMEOUT]: '请求超时',
  [ApiErrorCode.DATABASE_ERROR]: '数据库操作失败',
  [ApiErrorCode.CACHE_ERROR]: '缓存操作失败',

  // 参数错误
  [ApiErrorCode.INVALID_PARAMS]: '参数无效',
  [ApiErrorCode.VALIDATION_ERROR]: '数据验证失败',
  [ApiErrorCode.INVALID_STOCK_CODE]: '无效的股票代码',
  [ApiErrorCode.INVALID_DATE_RANGE]: '无效的日期范围',
  [ApiErrorCode.INVALID_KLINE_TYPE]: '无效的K线类型',
  [ApiErrorCode.MISSING_REQUIRED_FIELD]: '缺少必填字段',
  [ApiErrorCode.PARAM_TYPE_ERROR]: '参数类型错误',

  // 数据不存在
  [ApiErrorCode.NOT_FOUND]: '资源不存在',
  [ApiErrorCode.STOCK_NOT_FOUND]: '股票不存在',
  [ApiErrorCode.DATA_NOT_FOUND]: '数据不存在',
  [ApiErrorCode.KLINE_DATA_EMPTY]: 'K线数据为空',
  [ApiErrorCode.STATS_NOT_COMPUTED]: '统计数据未计算，请先执行统计',
  [ApiErrorCode.RULE_NOT_FOUND]: '规则不存在',
  [ApiErrorCode.ANNOTATION_NOT_FOUND]: '标注不存在',

  // 业务逻辑错误
  [ApiErrorCode.BUSINESS_ERROR]: '业务处理失败',
  [ApiErrorCode.TASK_ALREADY_RUNNING]: '任务正在运行中',
  [ApiErrorCode.TASK_NOT_RUNNING]: '任务未在运行',
  [ApiErrorCode.CALCULATION_FAILED]: '计算失败',
  [ApiErrorCode.INSUFFICIENT_DATA]: '数据量不足，无法完成计算',
  [ApiErrorCode.DUPLICATE_RESOURCE]: '资源已存在',
  [ApiErrorCode.OPERATION_FAILED]: '操作失败',

  // 权限错误
  [ApiErrorCode.UNAUTHORIZED]: '未授权访问',
  [ApiErrorCode.FORBIDDEN]: '权限不足',
  [ApiErrorCode.RATE_LIMITED]: '请求过于频繁，请稍后再试',

  // 外部服务错误
  [ApiErrorCode.FUTU_API_ERROR]: '富途接口异常',
  [ApiErrorCode.NETWORK_ERROR]: '网络连接失败',
  [ApiErrorCode.EXTERNAL_SERVICE_ERROR]: '外部服务异常',
};

/**
 * 获取错误信息（优先使用后端返回的 message，回退到本地 ERROR_MESSAGES）
 */
export function getErrorMessage(code: number, customMessage?: string): string {
  if (customMessage) return customMessage;
  return ERROR_MESSAGES[code] ?? `未知错误 (code: ${code})`;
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
