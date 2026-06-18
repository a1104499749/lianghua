/**
 * 统一 API 错误码（前端）
 *
 * 错误码值必须与后端 backend/presentation/api/v1/api_utils.py ApiErrorCode 保持完全一致。
 *    来源：docs/V3_ARCHITECTURE_REDESIGN.md §4.3.3 + v2.7 api_utils.py
 *
 * 命名规则：
 *   - 0: 成功
 *   - 1xxx: 系统级错误
 *   - 2xxx: 参数/验证错误
 *   - 3xxx: 数据不存在
 *   - 4xxx: 业务逻辑错误
 *   - 5xxx: 权限/认证错误
 *   - 6xxx: 外部服务错误
 */

export const API_SUCCESS = 0;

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

export interface ErrorMessages {
  [code: number]: string;
}

export const errorMessages: ErrorMessages = {
  [ApiErrorCode.SUCCESS]: '成功',

  // 系统级错误
  [ApiErrorCode.UNKNOWN]: '未知错误',
  [ApiErrorCode.INTERNAL_ERROR]: '服务器内部错误',
  [ApiErrorCode.SERVICE_UNAVAILABLE]: '服务暂不可用',
  [ApiErrorCode.TIMEOUT]: '请求超时，请稍后重试',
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

export function getErrorMessage(code: number): string {
  return errorMessages[code] ?? `未知错误 (code=${code})`;
}
