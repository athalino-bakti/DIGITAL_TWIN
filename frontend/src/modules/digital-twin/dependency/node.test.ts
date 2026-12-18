import { describe, expect, it } from 'vitest';
import { actualLabel, dayLabel, peopleLabel, planLabel } from './node';

describe('label kotak task', () => {
  it('tahun hanya ditulis bila berbeda dari tahun acuan', () => {
    expect(dayLabel('2026-03-02', '2026')).toBe('2 Mar');
    expect(planLabel({ planned_start: '2026-12-28', planned_finish: '2027-01-05' }, '2026')).toBe('28 Des – 5 Jan 2027');
  });

  it('membedakan belum mulai, sedang berjalan, dan selesai', () => {
    expect(actualLabel({ actual_start: null, actual_finish: null }, '2026')).toBe('belum mulai');
    expect(actualLabel({ actual_start: '2026-03-03', actual_finish: null }, '2026')).toBe('mulai 3 Mar');
    expect(actualLabel({ actual_start: '2026-03-03', actual_finish: '2026-03-09' }, '2026')).toBe('3 Mar – 9 Mar');
  });

  it('meringkas pelaksana', () => {
    expect(peopleLabel([])).toBe('Belum ada pelaksana');
    expect(peopleLabel(['Sari'])).toBe('Sari');
    expect(peopleLabel(['Sari', 'Budi', 'Nina'])).toBe('Sari +2');
  });
});
