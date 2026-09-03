import { AuthLoginResponse, AuthTemporaryPasswordResponse, AuthUser } from '@/types/userinfo';
// Keep authentication calls on the low-level client module. Importing from the
// aggregate API barrel creates a module cycle (the barrel re-exports every API
// module), which can leave `changePassword` in the temporal dead zone during
// the first client-side evaluation/Fast Refresh pass.
import { GET, POST } from './client';

// Auth routes are served directly by FastAPI and may be wrapped by the legacy
// API response middleware. Keep consumers independent of that deployment detail.
export const unwrapAuthResponse = <T>(response: { data: any }): T =>
  response.data?.success !== undefined && 'data' in response.data ? response.data.data : response.data;

export const login = (email: string, password: string) =>
  POST<{ email: string; password: string }, AuthLoginResponse>('/api/v1/auth/login', { email, password });

export const getCurrentUser = () => GET<undefined, AuthUser>('/api/v1/auth/me');

export const logout = () => POST<undefined, void>('/api/v1/auth/logout');

export const initialPasswordChange = (new_password: string) =>
  POST<{ new_password: string }, AuthUser>('/api/v1/auth/password/initial-change', { new_password });

export const changePassword = (current_password: string, new_password: string) =>
  POST<{ current_password: string; new_password: string }, AuthUser>('/api/v1/auth/password/change', {
    current_password,
    new_password,
  });

export const listUsers = () => GET<undefined, AuthUser[]>('/api/v1/admin/users');

export const inviteUser = (data: { email: string; display_name: string; role?: string }) =>
  POST<typeof data, AuthTemporaryPasswordResponse>('/api/v1/admin/users', data);

export const resetUserPassword = (userId: string) =>
  POST<undefined, AuthTemporaryPasswordResponse>(`/api/v1/admin/users/${userId}/reset-password`);
