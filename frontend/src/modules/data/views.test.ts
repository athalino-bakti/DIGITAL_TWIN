import { describe, expect, it } from 'vitest';
import { PERM } from '../../shared/auth/permissions';
import { dataViews, groupViews } from './views';

describe('groupViews (DIG-215)', () => {
  it('memuat setiap tab tepat satu kali, urutannya sama dengan dataViews', () => {
    expect(groupViews(dataViews).flatMap((group) => group.views)).toEqual(dataViews);
  });

  it('tidak menampilkan kelompok yang semua tabnya di luar izin', () => {
    const developer = dataViews.filter((view) => view.permission === PERM.masterDataRead || view.permission === PERM.workloadReadOwn);
    expect(groupViews(developer).map((group) => group.label)).toEqual(['Master data', 'Task dan pencatatan']);
  });

  it('Proyek tetap tab pertama, tujuan pengalihan alamat yang tidak boleh dibuka (UAT-20)', () => {
    expect(dataViews[0].key).toBe('proyek');
  });
});
