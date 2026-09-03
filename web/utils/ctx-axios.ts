import { getApiBaseUrl } from '@/client/api/base-url';
import axios from 'axios';

const api = axios.create({
  baseURL: getApiBaseUrl(),
  withCredentials: true,
});

api.defaults.timeout = 10000;

api.interceptors.response.use(
  response => response.data,
  err => {
    if (typeof window !== 'undefined' && err?.response) {
      const code = err.response.data?.detail?.code ?? err.response.data?.code;
      if (err.response.status === 401 && !window.location.pathname.startsWith('/login')) {
        window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
      } else if (err.response.status === 403 && code === 'PASSWORD_CHANGE_REQUIRED') {
        window.location.assign('/change-password');
      } else if (err.response.status === 403 && !window.location.pathname.startsWith('/access-denied')) {
        window.location.assign('/access-denied');
      }
    }
    return Promise.reject(err);
  },
);

export default api;
