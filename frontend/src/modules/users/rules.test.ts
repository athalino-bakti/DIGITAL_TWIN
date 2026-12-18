import { describe, expect, it } from 'vitest';
import type { ResourceOption, RoleOption, UserAccount } from './api';
import { filterUsers, normalizeUsername, resourceTakenBy, roleNames, summary, toggleRole, validatePassword, validateUser, type UserValues } from './rules';

const ROLES: RoleOption[] = [
  { role_code: 'admin_data', role_name: 'Administrator Data', description: '' },
  { role_code: 'admin_it', role_name: 'Admin IT', description: '' },
  { role_code: 'kaur_asman', role_name: 'Kaur/Asman', description: '' },
  { role_code: 'system_analyst', role_name: 'System Analyst', description: '' },
];

const values = (overrides: Partial<UserValues> = {}): UserValues => ({
  username: 'tw.rasya', full_name: 'Rasya', password: 'awal-puti-2026', confirm: 'awal-puti-2026', resource_id: '', roles: [], ...overrides,
});

const user = (overrides: Partial<UserAccount> = {}): UserAccount => ({
  user_id: 1, username: 'tw.rasya', full_name: 'Rasya tWinner', resource_id: null, resource_name: null, is_active: true,
  created_at: '2026-12-18T01:00:00Z', last_login_at: null, roles: ['system_analyst'], ...overrides,
});

describe('validateUser', () => {
  it('menerima akun baru yang lengkap dan menormalkan username', () => {
    expect(validateUser(values({ username: '  TW.Rasya ' }), true, 8, false)).toEqual({});
    expect(normalizeUsername('  TW.Rasya ')).toBe('tw.rasya');
  });

  it('menolak username, nama, dan password yang salah', () => {
    const errors = validateUser(values({ username: 'a b', full_name: ' ', password: 'pendek', confirm: 'pendek' }), true, 8, false);
    expect(Object.keys(errors).sort()).toEqual(['full_name', 'password', 'username']);
  });

  it('meminta konfirmasi password yang sama', () => {
    expect(validatePassword('awal-puti-2026', 'beda-puti-2026', 8)).toEqual({ confirm: 'Password tidak sama' });
  });

  it('tidak memeriksa username dan password saat mengubah akun lama', () => {
    expect(validateUser(values({ username: '', password: '', confirm: '' }), false, 8, false)).toEqual({});
  });

  it('menahan admin melepas role Admin IT dari dirinya sendiri', () => {
    expect(validateUser(values({ roles: ['kaur_asman'] }), false, 8, true).roles).toMatch(/akun sendiri/);
    expect(validateUser(values({ roles: ['admin_it'] }), false, 8, true)).toEqual({});
    expect(validateUser(values({ roles: [] }), false, 8, false)).toEqual({});
  });
});

describe('role', () => {
  it('menyusun role mengikuti urutan pilihan', () => {
    expect(toggleRole(['system_analyst'], 'admin_data', true, ROLES)).toEqual(['admin_data', 'system_analyst']);
    expect(toggleRole(['admin_data', 'system_analyst'], 'admin_data', false, ROLES)).toEqual(['system_analyst']);
  });

  it('menampilkan nama role, atau kodenya bila tidak dikenal', () => {
    expect(roleNames(['admin_it', 'lama'], ROLES)).toEqual(['Admin IT', 'lama']);
  });
});

describe('daftar akun', () => {
  const users = [
    user(),
    user({ user_id: 2, username: 'davi', full_name: 'Davi Ardian', resource_id: 'RES-002', resource_name: 'Davi', roles: ['admin_data'] }),
    user({ user_id: 3, username: 'lama', full_name: 'Akun Lama', is_active: false, roles: [] }),
    user({ user_id: 4, username: 'baru', full_name: 'Akun Baru', roles: [] }),
  ];

  it('mencari di nama, username, anggota, dan nama role', () => {
    expect(filterUsers(users, 'administrator', ROLES).map((u) => u.username)).toEqual(['davi']);
    expect(filterUsers(users, 'res-002', ROLES).map((u) => u.username)).toEqual(['davi']);
    expect(filterUsers(users, '  ', ROLES)).toHaveLength(4);
  });

  it('meringkas akun nonaktif dan akun aktif tanpa role', () => {
    expect(summary(users)).toBe('4 akun · 1 nonaktif · 1 belum punya role');
    expect(summary([user()])).toBe('1 akun');
  });
});

describe('tautan anggota', () => {
  it('mewajibkan tautan untuk role Anggota Tim', () => {
    expect(validateUser(values({ roles: ['anggota_tim'] }), true, 8, false).resource_id).toMatch(/wajib/);
    expect(validateUser(values({ roles: ['anggota_tim'], resource_id: 'RES-001' }), true, 8, false)).toEqual({});
  });

  it('menandai anggota yang sudah dipakai akun lain, tetapi tidak tautan milik akun sendiri', () => {
    const linked: ResourceOption = { resource_id: 'RES-001', resource_name: 'Davi', linked_username: 'davi' };
    expect(resourceTakenBy(linked, null)).toBe('davi');
    expect(resourceTakenBy(linked, 'tw.rasya')).toBe('davi');
    expect(resourceTakenBy(linked, 'davi')).toBeNull();
    expect(resourceTakenBy({ ...linked, linked_username: null }, null)).toBeNull();
  });
});
