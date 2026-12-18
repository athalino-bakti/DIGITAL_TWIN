import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ApiError } from '../../shared/api/client';
import type { UserAccount, UserCreate, UserOptions, UserUpdate } from './api';
import { MEMBER_ROLE, normalizeUsername, resourceTakenBy, toggleRole, validateUser, type UserErrors, type UserValues } from './rules';

type Props = {
  account: UserAccount | null;
  options: UserOptions;
  isSelf: boolean;
  onCreate: (input: UserCreate) => Promise<void>;
  onUpdate: (input: UserUpdate) => Promise<void>;
  onClose: () => void;
};

const KEYS: (keyof UserValues)[] = ['username', 'full_name', 'password', 'confirm', 'resource_id', 'roles'];

function initialValues(account: UserAccount | null): UserValues {
  return {
    username: account?.username ?? '',
    full_name: account?.full_name ?? '',
    password: '',
    confirm: '',
    resource_id: account?.resource_id ?? '',
    roles: account?.roles ?? [],
  };
}

export function UserForm({ account, options, isSelf, onCreate, onUpdate, onClose }: Props) {
  const isNew = account === null;
  const dialog = useRef<HTMLDialogElement>(null);
  const [values, setValues] = useState(() => initialValues(account));
  const [errors, setErrors] = useState<UserErrors>({});
  const [saving, setSaving] = useState(false);
  const min = options.min_password_length;

  useEffect(() => { dialog.current?.showModal(); }, []);

  function set<K extends keyof UserValues>(key: K, value: UserValues[K]) {
    setValues((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined, form: undefined }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateUser(values, isNew, min, isSelf);
    setErrors(found);
    if (Object.keys(found).length) return;
    const resourceId = values.resource_id || null;
    setSaving(true);
    try {
      if (isNew) {
        await onCreate({ username: normalizeUsername(values.username), full_name: values.full_name.trim(), password: values.password, resource_id: resourceId, roles: values.roles });
      } else {
        await onUpdate({ full_name: values.full_name.trim(), resource_id: resourceId, roles: values.roles });
      }
    } catch (error) {
      if (error instanceof ApiError) {
        const fields = error.fieldErrors();
        const general = error.issues.find((issue) => !issue.field || !KEYS.includes(issue.field as keyof UserValues));
        setErrors({ ...fields, form: general?.message ?? (Object.keys(fields).length ? undefined : error.message) });
      } else {
        setErrors({ form: 'API belum terhubung. Periksa koneksi lalu coba lagi.' });
      }
      setSaving(false);
    }
  }

  const field = (key: keyof UserValues) => ({
    id: `user-${key}`,
    'aria-invalid': errors[key] ? true : undefined,
    'aria-describedby': errors[key] ? `user-${key}-error` : undefined,
  });
  const message = (key: keyof UserValues) => errors[key] && <span className="field-error" id={`user-${key}-error`}>{errors[key]}</span>;

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="user-form-title" onCancel={(event) => { event.preventDefault(); if (!saving) onClose(); }}>
      <form onSubmit={submit} noValidate>
        <div className="dialog-heading">
          <h2 id="user-form-title">{isNew ? 'Tambah akun' : `Ubah akun ${account.username}`}</h2>
        </div>
        <div className="dialog-body form-grid">
          {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}

          <div className="field-row">
            {isNew && <label className="field" htmlFor="user-username">
              <span>Username</span>
              <input {...field('username')} value={values.username} maxLength={50} autoComplete="off" spellCheck={false} onChange={(e) => set('username', e.target.value)} />
              {message('username') ?? <span className="field-hint">Huruf kecil, angka, titik, _ atau -</span>}
            </label>}
            <label className="field" htmlFor="user-full_name">
              <span>Nama lengkap</span>
              <input {...field('full_name')} value={values.full_name} maxLength={200} onChange={(e) => set('full_name', e.target.value)} />
              {message('full_name')}
            </label>
          </div>

          {isNew && <div className="field-row">
            <label className="field" htmlFor="user-password">
              <span>Password awal</span>
              <input {...field('password')} type="password" value={values.password} maxLength={256} autoComplete="new-password" onChange={(e) => set('password', e.target.value)} />
              {message('password') ?? <span className="field-hint">Minimal {min} karakter. Sampaikan langsung ke pemilik akun.</span>}
            </label>
            <label className="field" htmlFor="user-confirm">
              <span>Ulangi password</span>
              <input {...field('confirm')} type="password" value={values.confirm} maxLength={256} autoComplete="new-password" onChange={(e) => set('confirm', e.target.value)} />
              {message('confirm')}
            </label>
          </div>}

          <label className="field" htmlFor="user-resource_id">
            <span>Tautan anggota <small>opsional</small></span>
            <select {...field('resource_id')} value={values.resource_id} onChange={(e) => set('resource_id', e.target.value)}>
              <option value="">Tidak ditautkan</option>
              {options.resources.map((r) => {
                const takenBy = resourceTakenBy(r, account?.username ?? null);
                return <option key={r.resource_id} value={r.resource_id} disabled={takenBy !== null}>{r.resource_id} · {r.resource_name}{takenBy ? ` (dipakai akun ${takenBy})` : ''}</option>;
              })}
            </select>
            {message('resource_id') ?? <span className="field-hint">{values.roles.includes(MEMBER_ROLE) ? 'Wajib untuk Anggota Tim' : 'Diisi bila akun ini milik salah satu anggota tim'}. Satu anggota hanya bisa tertaut ke satu akun.</span>}
          </label>

          <fieldset className="field" aria-describedby={errors.roles ? 'user-roles-error' : undefined}>
            <legend>Role aplikasi <small>bisa lebih dari satu</small></legend>
            <div className="choice-grid">
              {options.roles.map((role) => (
                <label key={role.role_code} className="checkbox choice" title={role.description}>
                  <input type="checkbox" checked={values.roles.includes(role.role_code)} onChange={(e) => set('roles', toggleRole(values.roles, role.role_code, e.target.checked, options.roles))} />
                  <span>{role.role_name}</span>
                </label>
              ))}
            </div>
            {message('roles') ?? (values.roles.length === 0 && <span className="field-hint">Tanpa role, akun bisa login tetapi belum bisa membuka halaman apa pun.</span>)}
          </fieldset>
        </div>
        <div className="dialog-actions">
          <button type="button" className="button button-ghost" onClick={onClose} disabled={saving}>Batal</button>
          <button type="submit" className="button" disabled={saving}>{saving ? 'Menyimpan…' : 'Simpan'}</button>
        </div>
      </form>
    </dialog>
  );
}
