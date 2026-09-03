import axios, { AxiosError, AxiosRequestConfig, AxiosResponse } from 'axios';
import { getApiBaseUrl } from './base-url';

export type ResponseType<T = any> = {
  data: T;
  err_code: string | null;
  err_msg: string | null;
  success: boolean;
};

export type ApiResponse<T = any, D = any> = AxiosResponse<ResponseType<T>, D>;

export type SuccessTuple<T = any, D = any> = [null, T, ResponseType<T>, ApiResponse<T, D>];

export type FailedTuple<T = any, D = any> = [Error | AxiosError<T, D>, null, null, null];

const ins = axios.create({
  baseURL: getApiBaseUrl(),
  withCredentials: true,
});

const LONG_TIME_API: string[] = [
  '/db/add',
  '/db/test/connect',
  '/db/summary',
  '/params/file/load',
  '/chat/prepare',
  '/model/start',
  '/model/stop',
  '/editor/sql/run',
  '/sql/editor/submit',
  '/editor/chart/run',
  '/chart/editor/submit',
  '/document/upload',
  '/document/sync',
  '/agent/install',
  '/agent/uninstall',
  '/personal/agent/upload',
];

ins.interceptors.request.use(request => {
  const isLongTimeApi = LONG_TIME_API.some(item => request.url && request.url.indexOf(item) >= 0);
  if (!request.timeout) {
    request.timeout = isLongTimeApi ? 60000 : 100000;
  }
  return request;
});

ins.interceptors.response.use(
  response => response,
  error => {
    if (typeof window !== 'undefined' && error?.response) {
      const status = error.response.status;
      const requestUrl = String(error.config?.url ?? '');
      // Authentication probes and login failures are handled by AuthProvider and
      // the login form. Redirecting from this interceptor while a session is being
      // established creates a competing navigation and can make the first submit
      // appear to do nothing.
      const isAuthRequest = requestUrl.includes('/api/v1/auth/');
      if (status === 401 && !isAuthRequest && !window.location.pathname.startsWith('/login')) {
        window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
      } else if (status === 403 && !window.location.pathname.startsWith('/access-denied')) {
        window.location.assign('/access-denied');
      }
    }
    return Promise.reject(error);
  },
);

export const GET = <Params = any, Response = any, D = any>(
  url: string,
  params?: Params,
  config?: AxiosRequestConfig<D>,
) => {
  return ins.get<Params, ApiResponse<Response>>(url, { params, ...config });
};

export const POST = <Data = any, Response = any, D = any>(url: string, data?: Data, config?: AxiosRequestConfig<D>) => {
  return ins.post<Data, ApiResponse<Response>>(url, data, config);
};

export const PATCH = <Data = any, Response = any, D = any>(
  url: string,
  data?: Data,
  config?: AxiosRequestConfig<D>,
) => {
  return ins.patch<Data, ApiResponse<Response>>(url, data, config);
};

export const PUT = <Data = any, Response = any, D = any>(url: string, data?: Data, config?: AxiosRequestConfig<D>) => {
  return ins.put<Data, ApiResponse<Response>>(url, data, config);
};

export const DELETE = <Params = any, Response = any, D = any>(
  url: string,
  params?: Params,
  config?: AxiosRequestConfig<D>,
) => {
  return ins.delete<Params, ApiResponse<Response>>(url, { params, ...config });
};
