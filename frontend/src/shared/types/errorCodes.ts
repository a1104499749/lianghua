/**
 * 统一 API 错误码（前端）
 *
 * ⚠️ 错误码值必须与后端 backend/web/api/api_utils.py ApiErrorCode 保持完全一致。
 *    来源：docs/V3_ARCHITECTURE_REDESIGN.md §4.3.3 + V2 api_utils.py
 *
 * 命名规则：
 *   - 0: 成功
 *   - 1xxx: 系统级错误
 *   - 2xxx: 参数/验证错误
 *   - 3xxx: 业务逻辑错误
 *   - 4xxx: 权限/认证错误
 *   - 5xxx: 外部服务错误
 */

export const API_SUCCESS = 0;

export enum ApiErrorCode {
  SUCCESS = 0,
  // 系统级
  UNKNOWN = -1,
  INTERNAL_ERROR = 1001,
  DATABASE_ERROR = 1004,
  CACHE_ERROR = 1005,
  // 参数/验证
  INVALID_PARAMS = 2001,
  VALIDATION_ERROR = 2002,
  INVALID_STOCK_CODE = 2003,
  INVALID_DATE_RANGE = 2004,
  // 业务逻辑
  NOT_FOUND = 3001,
  STOCK_NOT_FOUND = 3002,
  BUSINESS_ERROR = 4001,
  TASK_ALREADY_RUNNING = 4002,
  // 权限
  UNAUTHORIZED = 5001,
  // 外部服务
  FUTU_API_ERROR = 6001,
  EXTERNAL_SERVICE_ERROR = 6002,
}

export interface ErrorMessages {
  [code: number]: string;
}

export const errorMessages: ErrorMessages = {
  [ApiErrorCode.SUCCESS]: '成功',
  [ApiErrorCode.UNKNOWN]: '未知错误',
  [ApiErrorCode.INTERNAL_ERROR]: '服务器内部错误',
  [ApiErrorCode.DATABASE_ERROR]: '数据库错误',
  [ApiErrorCode.CACHE_ERROR]: '缓存错误',
  [ApiErrorCode.INVALID_PARAMS]: '参数无效',
  [ApiErrorCode.VALIDATION_ERROR]: '参数验证失败',
  [ApiErrorCode.INVALID_STOCK_CODE]: '股票代码无效',
  [ApiErrorCode.INVALID_DATE_RANGE]: '日期范围无效',
  [ApiErrorCode.NOT_FOUND]: '资源不存在',
  [ApiErrorCode.STOCK_NOT_FOUND]: '股票不存在',
  [ApiErrorCode.BUSINESS_ERROR]: '业务错误',
  [ApiErrorCode.TASK_ALREADY_RUNNING]: '任务已在运行中',
  [ApiErrorCode.UNAUTHORIZED]: '未授权',
  [ApiErrorCode.FUTU_API_ERROR]: '富途 API 错误',
  [ApiErrorCode.EXTERNAL_SERVICE_ERROR]: '外部服务错误',
};

export function getErrorMessage(code: number): string {
  return errorMessages[code] ?? `未知错误 (code=${code})`;
}
