import type { ResourceOption, RoleOption, UserAccount } from './api';

/** Kode role yang memberi izin kelola akun (user:manage). Sama dengan ROLES di backend. */
export const ADMIN_ROLE = 'admin_it';
/** Role yang datanya disaring lewat tautan anggota (DIG-19), jadi wajib ditautkan. */
export const MEMBER_ROLE = 'anggota_tim';
export const USERNAME_PATTERN = /^[a-z0-9._-]{3,50}$/;

export type UserValues = { username: string; full_name: string; password: string; confirm: string; resource_id: string; roles: string[] };
export type UserErrors = Partial<Record<keyof UserValues | 'form', string>>;

/** Sama dengan normalisasi backend dan CLI create_user. */
export const normalizeUsername = (value: string) => value.trim().toLowerCase();

export function validatePassword(password: string, confirm: string, minLength: number): UserErrors {
  const errors: UserErrors = {};
  if (password.length < minLength) errors.password = `Minimal ${minLength} karakter`;
  else if (password.length > 256) errors.password = 'Maksimal 256 karakter';
  if (!errors.password && password !== confirm) errors.confirm = 'Password tidak sama';
  return errors;
}

/** Validasi form. Akun baru wajib username dan password; akun lama hanya nama dan role. */
export function validateUser(values: UserValues, isNew: boolean, minLength: number, isSelf: boolean): UserErrors {
  const errors: UserErrors = {};
  if (isNew && !USERNAME_PATTERN.test(normalizeUsername(values.username))) errors.username = '3-50 karakter: huruf kecil, angka, titik, _ atau -';
  if (!values.full_name.trim()) errors.full_name = 'Nama wajib diisi';
  if (isNew) Object.assign(errors, validatePassword(values.password, values.confirm, minLength));
  if (isSelf && !values.roles.includes(ADMIN_ROLE)) errors.roles = 'Role Admin IT tidak bisa dilepas dari akun sendiri';
  if (values.roles.includes(MEMBER_ROLE) && !values.resource_id) errors.resource_id = 'Akun Anggota Tim wajib ditautkan ke anggota';
  return errors;
}

/** Anggota yang sudah tertaut ke akun lain tidak bisa dipilih untuk akun ini. */
export function resourceTakenBy(resource: ResourceOption, username: string | null): string | null {
  return resource.linked_username && resource.linked_username !== username ? resource.linked_username : null;
}

/** Role mengikuti urutan daftar pilihan agar tampilan dan isi permintaan konsisten. */
export function toggleRole(current: string[], code: string, checked: boolean, options: RoleOption[]): string[] {
  return options.map((role) => role.role_code).filter((c) => (c === code ? checked : current.includes(c)));
}

export function roleNames(codes: string[], options: RoleOption[]): string[] {
  return codes.map((code) => options.find((role) => role.role_code === code)?.role_name ?? code);
}

/** Pencarian di nama, username, tautan anggota, dan nama role. */
export function filterUsers(users: UserAccount[], query: string, options: RoleOption[]): UserAccount[] {
  const q = query.trim().toLowerCase();
  if (!q) return users;
  return users.filter((user) =>
    [user.username, user.full_name, user.resource_id ?? '', user.resource_name ?? '', ...roleNames(user.roles, options)]
      .some((text) => text.toLowerCase().includes(q)),
  );
}

export function summary(users: UserAccount[]): string {
  const inactive = users.filter((u) => !u.is_active).length;
  const noRole = users.filter((u) => u.is_active && u.roles.length === 0).length;
  const parts = [`${users.length} akun`];
  if (inactive) parts.push(`${inactive} nonaktif`);
  if (noRole) parts.push(`${noRole} belum punya role`);
  return parts.join(' · ');
}
