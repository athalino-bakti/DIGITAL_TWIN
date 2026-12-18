import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../../shared/api/client';
import { useAuth } from '../../shared/auth/AuthProvider';
import { PasswordDialog } from './PasswordDialog';
import { UserForm } from './UserForm';
import { createUser, getUserOptions, listUsers, resetPassword, updateUser, type UserAccount, type UserCreate, type UserOptions, type UserUpdate } from './api';
import { filterUsers, roleNames, summary } from './rules';

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; users: UserAccount[]; options: UserOptions };
type Notice = { tone: 'success' | 'danger'; text: string };

const dateTime = new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const formatDateTime = (value: string | null) => (value ? dateTime.format(new Date(value)) : 'Belum pernah');

/** Halaman Kelola user (DIG-243). Hanya untuk Admin IT; backend tetap menolak peran lain (403). */
export function UsersPage() {
  const { user: me } = useAuth();
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [query, setQuery] = useState('');
  const [editing, setEditing] = useState<UserAccount | 'new' | null>(null);
  const [resetting, setResetting] = useState<UserAccount | null>(null);
  const [confirmToggle, setConfirmToggle] = useState<number | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);

  const refresh = useCallback((signal?: AbortSignal) => {
    Promise.all([listUsers(signal), getUserOptions(signal)])
      .then(([users, options]) => setLoad({ state: 'ready', users, options }))
      .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === 'AbortError')) setLoad({ state: 'error' }); });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  const users = load.state === 'ready' ? load.users : [];
  const options = load.state === 'ready' ? load.options : null;
  const shown = options ? filterUsers(users, query, options.roles) : [];
  const isSelf = (account: UserAccount) => account.user_id === me?.user_id;

  async function create(input: UserCreate) {
    const saved = await createUser(input);
    setEditing(null);
    setNotice({ tone: 'success', text: `Akun ${saved.username} dibuat. Sampaikan password awalnya langsung ke ${saved.full_name}.` });
    refresh();
  }

  async function update(account: UserAccount, input: UserUpdate) {
    const saved = await updateUser(account.user_id, input);
    setEditing(null);
    setNotice({ tone: 'success', text: `Akun ${saved.username} tersimpan.` });
    refresh();
  }

  async function reset(account: UserAccount, password: string) {
    await resetPassword(account.user_id, password);
    setResetting(null);
    setNotice({ tone: 'success', text: `Password ${account.username} sudah direset.` });
  }

  async function toggleActive(account: UserAccount) {
    try {
      const saved = await updateUser(account.user_id, { is_active: !account.is_active });
      setNotice({ tone: 'success', text: saved.is_active ? `Akun ${saved.username} diaktifkan lagi.` : `Akun ${saved.username} dinonaktifkan dan tidak bisa login.` });
      refresh();
    } catch (error) {
      setNotice({ tone: 'danger', text: error instanceof ApiError ? error.message : 'API belum terhubung. Coba lagi.' });
    } finally {
      setConfirmToggle(null);
    }
  }

  return (
    <section className="module-panel" aria-labelledby="users-title">
      <div className="panel-heading">
        <div>
          <h2 id="users-title">Daftar akun</h2>
          <p className="panel-subtitle">Akun login aplikasi dan role-nya. Akun dibuat Admin IT, tidak ada pendaftaran mandiri.</p>
        </div>
        <button type="button" className="button" disabled={load.state !== 'ready'} onClick={() => { setNotice(null); setEditing('new'); }}>Tambah akun</button>
      </div>

      {load.state === 'ready' && users.length > 0 && (
        <div className="panel-toolbar">
          <p className="toolbar-summary">{summary(users)}</p>
          <label className="field users-search"><span className="visually-hidden">Cari akun</span><input type="search" placeholder="Cari nama, username, atau role" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
        </div>
      )}

      {notice && <p className={`inline-notice ${notice.tone}`} role="status">{notice.text}<button type="button" className="link-button" onClick={() => setNotice(null)}>Tutup</button></p>}

      {load.state === 'loading' && <div className="empty-state"><p>Memuat akun…</p></div>}
      {load.state === 'error' && (
        <div className="empty-state">
          <h3>Daftar akun belum bisa dimuat</h3>
          <p>Pastikan API dan basis data sudah berjalan.</p>
          <button type="button" className="button button-ghost" onClick={() => { setLoad({ state: 'loading' }); refresh(); }}>Coba lagi</button>
        </div>
      )}
      {load.state === 'ready' && shown.length === 0 && (
        <div className="empty-state"><p>{query ? 'Tidak ada akun yang cocok dengan pencarian.' : 'Belum ada akun.'}</p></div>
      )}

      {options && shown.length > 0 && (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Akun</th>
                <th scope="col">Role</th>
                <th scope="col">Anggota</th>
                <th scope="col">Login terakhir</th>
                <th scope="col">Status</th>
                <th scope="col"><span className="visually-hidden">Aksi</span></th>
              </tr>
            </thead>
            <tbody>
              {shown.map((account) => (
                <tr key={account.user_id}>
                  <td className="cell-project">
                    <strong className="cell-title">{account.full_name}{isSelf(account) && <span className="text-muted"> (kamu)</span>}</strong>
                    <span className="text-data cell-sub">{account.username}</span>
                  </td>
                  <td>
                    {account.roles.length
                      ? <span className="chip-list">{roleNames(account.roles, options.roles).map((name) => <span key={name} className="status-pill">{name}</span>)}</span>
                      : <span className="status-pill status-on_hold">Belum ada role</span>}
                  </td>
                  <td>{account.resource_id ? <>{account.resource_name ?? account.resource_id}<span className="text-data cell-sub">{account.resource_id}</span></> : <span className="text-muted">—</span>}</td>
                  <td className="nowrap">{formatDateTime(account.last_login_at)}</td>
                  <td>{account.is_active ? <span className="status-pill status-released">Aktif</span> : <span className="status-pill danger">Nonaktif</span>}</td>
                  <td>
                    <div className="row-actions">
                      {confirmToggle === account.user_id ? (
                        <>
                          <span className="text-body-sm">{account.is_active ? 'Nonaktifkan?' : 'Aktifkan?'}</span>
                          <button type="button" className={`button button-ghost${account.is_active ? ' button-danger' : ''}`} onClick={() => toggleActive(account)}>Ya</button>
                          <button type="button" className="button button-ghost" onClick={() => setConfirmToggle(null)}>Batal</button>
                        </>
                      ) : (
                        <>
                          <button type="button" className="button button-ghost" onClick={() => { setNotice(null); setEditing(account); }}>Ubah</button>
                          <button type="button" className="button button-ghost" onClick={() => { setNotice(null); setResetting(account); }}>Reset password</button>
                          {!isSelf(account) && <button type="button" className="button button-ghost" aria-label={`${account.is_active ? 'Nonaktifkan' : 'Aktifkan'} ${account.username}`} onClick={() => setConfirmToggle(account.user_id)}>{account.is_active ? 'Nonaktifkan' : 'Aktifkan'}</button>}
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {options && editing !== null && (
        <UserForm
          account={editing === 'new' ? null : editing}
          options={options}
          isSelf={editing !== 'new' && isSelf(editing)}
          onCreate={create}
          onUpdate={(input) => update(editing as UserAccount, input)}
          onClose={() => setEditing(null)}
        />
      )}
      {options && resetting && <PasswordDialog account={resetting} minLength={options.min_password_length} onSubmit={(password) => reset(resetting, password)} onClose={() => setResetting(null)} />}
    </section>
  );
}
