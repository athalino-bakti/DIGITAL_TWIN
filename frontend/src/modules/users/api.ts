import { apiGet, apiPatch, apiPost } from '../../shared/api/client';

/** Akun di halaman Kelola user (DIG-243). Hash password tidak pernah dikirim backend. */
export type UserAccount = {
  user_id: number;
  username: string;
  full_name: string;
  resource_id: string | null;
  resource_name: string | null;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  roles: string[];
};

export type RoleOption = { role_code: string; role_name: string; description: string };
/** `linked_username` terisi bila anggota sudah tertaut ke akun lain; satu anggota satu akun. */
export type ResourceOption = { resource_id: string; resource_name: string; linked_username: string | null };
export type UserOptions = { roles: RoleOption[]; resources: ResourceOption[]; min_password_length: number };

export type UserCreate = { username: string; full_name: string; password: string; resource_id: string | null; roles: string[] };
export type UserUpdate = Partial<{ full_name: string; resource_id: string | null; roles: string[]; is_active: boolean }>;

export const listUsers = (signal?: AbortSignal) => apiGet<UserAccount[]>('/users', signal);
export const getUserOptions = (signal?: AbortSignal) => apiGet<UserOptions>('/users/options', signal);
export const createUser = (input: UserCreate) => apiPost<UserAccount>('/users', input);
export const updateUser = (id: number, input: UserUpdate) => apiPatch<UserAccount>(`/users/${id}`, input);
export const resetPassword = (id: number, password: string) => apiPost<void>(`/users/${id}/password`, { password });
