/**
 * 测试工具 — 共享 Provider 包装
 *
 * 各领域组件测试通过 renderWithProviders 自动获得 QueryClientProvider，
 * 避免 6 个测试文件各自重复 QueryClient 配置（DRY）。
 *
 * 设计：每个测试用例创建独立 QueryClient，避免缓存污染。
 */
import type { RenderOptions } from '@testing-library/react';
import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactElement, ReactNode } from 'react';

/** 创建测试用 QueryClient（关闭 retry / 缓存 / windowFocus refetch） */
export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: 0,
        gcTime: 0,
        refetchOnWindowFocus: false,
      },
      mutations: { retry: false },
    },
  });
}

interface RenderWithProvidersOptions extends Omit<RenderOptions, 'wrapper'> {
  queryClient?: QueryClient;
}

/**
 * 渲染组件并自动包裹 QueryClientProvider。
 * 适用于直接调用 useQueryClient 或导入使用 React Query hooks 的组件。
 */
export function renderWithProviders(
  ui: ReactElement,
  options?: RenderWithProvidersOptions,
) {
  const { queryClient = createTestQueryClient(), ...rest } = options ?? {};
  const Wrapper: React.FC<{ children: ReactNode }> = ({ children }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return render(ui, { wrapper: Wrapper, ...rest });
}

/** 构造 Zustand store 的 mock 工厂：支持 selector 调用模式 */
export function mockStoreSelector<T>(state: T): (selector: (s: T) => unknown) => unknown {
  return (selector: (s: T) => unknown) => selector(state);
}
