import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ApiError } from '../../shared/api/client';
import type { UserAccount } from './api';
import { validatePassword, type UserErrors } from './rules';

type Props = {
  account: UserAccount;
  minLength: number;
  onSubmit: (password: string) => Promise<void>;
  onClose: () => void;
};

export function PasswordDialog({ account, minLength, onSubmit, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errors, setErrors] = useState<UserErrors>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => { dialog.current?.showModal(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validatePassword(password, confirm, minLength);
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await onSubmit(password);
    } catch (error) {
      setErrors(error instanceof ApiError ? { password: error.fieldErrors().password, form: error.fieldErrors().password ? undefined : error.message } : { form: 'API belum terhubung. Periksa koneksi lalu coba lagi.' });
      setSaving(false);
    }
  }

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="password-title" onCancel={(event) => { event.preventDefault(); if (!saving) onClose(); }}>
      <form onSubmit={submit} noValidate>
        <div className="dialog-heading">
          <h2 id="password-title">Reset password {account.username}</h2>
        </div>
        <div className="dialog-body form-grid">
          {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}
          <p className="text-body-sm">Password lama langsung tidak berlaku. Sampaikan password baru langsung ke {account.full_name}, bukan lewat grup.</p>
          <div className="field-row">
            <label className="field" htmlFor="reset-password">
              <span>Password baru</span>
              <input id="reset-password" type="password" value={password} maxLength={256} autoComplete="new-password" aria-invalid={errors.password ? true : undefined} aria-describedby={errors.password ? 'reset-password-error' : undefined} onChange={(e) => { setPassword(e.target.value); setErrors({}); }} />
              {errors.password ? <span className="field-error" id="reset-password-error">{errors.password}</span> : <span className="field-hint">Minimal {minLength} karakter</span>}
            </label>
            <label className="field" htmlFor="reset-confirm">
              <span>Ulangi password</span>
              <input id="reset-confirm" type="password" value={confirm} maxLength={256} autoComplete="new-password" aria-invalid={errors.confirm ? true : undefined} aria-describedby={errors.confirm ? 'reset-confirm-error' : undefined} onChange={(e) => { setConfirm(e.target.value); setErrors({}); }} />
              {errors.confirm && <span className="field-error" id="reset-confirm-error">{errors.confirm}</span>}
            </label>
          </div>
        </div>
        <div className="dialog-actions">
          <button type="button" className="button button-ghost" onClick={onClose} disabled={saving}>Batal</button>
          <button type="submit" className="button" disabled={saving}>{saving ? 'Menyimpan…' : 'Reset password'}</button>
        </div>
      </form>
    </dialog>
  );
}
