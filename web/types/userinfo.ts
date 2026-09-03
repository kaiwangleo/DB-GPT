export type Role = 'normal' | 'admin' | 'user';
export type PostUserAddParams = {
  user_channel: string;
  user_no: string;
  avatar_url?: string;
  role?: Role;
  nick_name?: string;
  email?: string;
  user_id?: string;
};

// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface UserInfoResponse extends PostUserAddParams {
  id?: string;
  display_name?: string;
  status?: string;
  password_change_required?: boolean;
}

export type AuthUser = {
  id: string;
  email: string;
  display_name: string;
  role: Role | string;
  status: string;
  password_change_required: boolean;
  // Legacy fields are retained for components that still consume them.
  user_id?: string;
  user_no?: string;
  user_channel?: string;
  nick_name?: string;
  avatar_url?: string;
};

export type AuthLoginResponse = {
  user: AuthUser;
  password_change_required: boolean;
};

export type AuthTemporaryPasswordResponse = AuthUser & { temporary_password: string };
