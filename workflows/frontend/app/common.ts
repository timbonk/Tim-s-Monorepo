export type UserProfileResponse = {
  id: string;
  name: string;
  email: string;
  avatar: string;
  is_password_set: boolean;
  interface_language?: string;
  interface_theme?: string;
  timezone?: string;
  last_login_at?: string;
  last_active_at?: string;
  last_login_ip?: string;
  created_at?: string;
};
