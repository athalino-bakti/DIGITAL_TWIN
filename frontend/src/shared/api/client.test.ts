// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { saveSession } from '../auth/session';
import { ApiError, apiDownload, apiGet, apiPost, apiPostForm, isApiUnreachable } from './client';

function respond(status: number, body?: unknown) {
  const fetchMock = vi.fn(async () => new Response(body === undefined ? null : JSON.stringify(body), { status }));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const headersOf = (fetchMock: ReturnType<typeof respond>) =>
  (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].headers as Record<string, string>;

describe('client API', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => vi.unstubAllGlobals());

  it('mengirim token Bearer bila ada sesi', async () => {
    saveSession('abc', 3600);
    const fetchMock = respond(200, { ok: true });
    await apiGet('/auth/me');
    expect(headersOf(fetchMock).Authorization).toBe('Bearer abc');
  });

  it('login tidak mengirim token lama dan 401-nya tidak menghapus sesi', async () => {
    saveSession('abc', 3600);
    const fetchMock = respond(401, { detail: 'Username atau password salah' });
    await expect(apiPost('/auth/login', {}, { auth: false })).rejects.toBeInstanceOf(ApiError);
    expect(headersOf(fetchMock).Authorization).toBeUndefined();
    expect(localStorage.getItem('dt-puti.session')).not.toBeNull();
  });

  it('FormData dikirim apa adanya tanpa Content-Type JSON', async () => {
    saveSession('abc', 3600);
    const fetchMock = respond(200, { ok: true });
    const form = new FormData();
    form.append('dry_run', 'true');
    await apiPostForm('/data/imports/project-plan', form);
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect(init.body).toBe(form);
    expect(headersOf(fetchMock)['Content-Type']).toBeUndefined();
    expect(headersOf(fetchMock).Authorization).toBe('Bearer abc');
  });

  it('401 dengan token menghapus sesi, 403 tidak', async () => {
    saveSession('abc', 3600);
    respond(403, { detail: 'Anda tidak punya izin untuk tindakan ini' });
    await expect(apiGet('/data/projects')).rejects.toMatchObject({ status: 403 });
    expect(localStorage.getItem('dt-puti.session')).not.toBeNull();
    respond(401, { detail: 'Token tidak valid' });
    await expect(apiGet('/auth/me')).rejects.toMatchObject({ status: 401 });
    expect(localStorage.getItem('dt-puti.session')).toBeNull();
  });

  it('pesan Pydantic diterjemahkan', async () => {
    respond(422, { detail: [{ loc: ['body', 'username'], msg: 'String should have at most 50 characters' }] });
    const error = await apiPost('/auth/login', {}).catch((e: unknown) => e);
    expect((error as ApiError).fieldErrors()).toEqual({ username: 'Maksimal 50 karakter' });
  });

  it.each([
    [new TypeError('Failed to fetch'), true],
    [new ApiError(502, []), true],
    [new ApiError(503, []), true],
    [new ApiError(504, []), true],
    [new ApiError(500, []), true],
    [new ApiError(500, [{ field: null, message: 'Kesalahan server' }]), false],
    [new ApiError(401, [{ field: null, message: 'x' }]), false],
    [new ApiError(422, []), false],
  ])('isApiUnreachable(%s) = %s', (error, expected) => {
    expect(isApiUnreachable(error)).toBe(expected);
  });

  describe('apiDownload', () => {
    function stubDownload() {
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
      const createObjectURL = vi.fn(() => 'blob:x');
      const revokeObjectURL = vi.fn();
      vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL }));
      return { click, createObjectURL, revokeObjectURL };
    }

    beforeEach(() => { vi.useFakeTimers(); });
    afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

    it('mengirim token dan memakai nama berkas dari Content-Disposition', async () => {
      saveSession('abc', 3600);
      const fetchMock = vi.fn(async () => new Response('a,b\n', {
        status: 200,
        headers: { 'Content-Type': 'text/csv', 'Content-Disposition': 'attachment; filename="baris_ditolak_job_2.csv"' },
      }));
      vi.stubGlobal('fetch', fetchMock);
      const { click, createObjectURL, revokeObjectURL } = stubDownload();
      const name = await apiDownload('/data/quality/rejected-rows.csv?job_id=2', 'cadangan.csv');
      expect(name).toBe('baris_ditolak_job_2.csv');
      expect(headersOf(fetchMock).Authorization).toBe('Bearer abc');
      expect(createObjectURL).toHaveBeenCalledOnce();
      expect(click).toHaveBeenCalledOnce();
      // Dicabut belakangan: pencabutan tepat setelah klik dapat membatalkan unduhan (DIG-251).
      expect(revokeObjectURL).not.toHaveBeenCalled();
      vi.runAllTimers();
      expect(revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:x');
    });

    it('memakai nama cadangan bila Content-Disposition tidak ada', async () => {
      vi.stubGlobal('fetch', vi.fn(async () => new Response('a\n', { status: 200 })));
      stubDownload();
      expect(await apiDownload('/x.csv', 'cadangan.csv')).toBe('cadangan.csv');
    });

    it('galat API menjadi ApiError dengan pesan detail, 401 menghapus sesi', async () => {
      saveSession('abc', 3600);
      const { click } = stubDownload();
      respond(404, { detail: 'Job impor 99 tidak ditemukan' });
      await expect(apiDownload('/x.csv', 'x.csv')).rejects.toMatchObject({ status: 404, message: 'Job impor 99 tidak ditemukan' });
      expect(localStorage.getItem('dt-puti.session')).not.toBeNull();
      respond(401, { detail: 'Token tidak valid' });
      await expect(apiDownload('/x.csv', 'x.csv')).rejects.toMatchObject({ status: 401 });
      expect(localStorage.getItem('dt-puti.session')).toBeNull();
      expect(click).not.toHaveBeenCalled();
    });
  });
});
