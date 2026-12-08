import { describe, expect, it } from 'vitest';
import { rangeWarning, sumPoints } from './planning';

const LEVELS = [{ complexity_id: 'CX-M', complexity_name: 'Medium', min_days: 2, max_days: 5, load_weight: 0.6, task_count: 1 }];

describe('rangeWarning', () => {
  it('batas rentang masih dianggap sesuai', () => {
    expect(rangeWarning({ complexity_id: 'CX-M', estimated_days: 2 }, LEVELS)).toBeNull();
    expect(rangeWarning({ complexity_id: 'CX-M', estimated_days: 5 }, LEVELS)).toBeNull();
  });

  it('menyebut level dan rentangnya bila di luar', () => {
    expect(rangeWarning({ complexity_id: 'CX-M', estimated_days: 5.5 }, LEVELS)).toBe('di luar rentang Medium (2–5 hari)');
    expect(rangeWarning({ complexity_id: 'CX-M', estimated_days: 1 }, LEVELS)).not.toBeNull();
  });

  it('diam bila level belum dimuat', () => {
    expect(rangeWarning({ complexity_id: 'CX-M', estimated_days: 99 }, [])).toBeNull();
  });
});

describe('sumPoints', () => {
  it('menjumlah yang terisi dan menghitung yang kosong', () => {
    expect(sumPoints([{ story_points: 5 }, { story_points: null }, { story_points: 3 }])).toEqual({ total: 8, missing: 1 });
  });
});
