import { describe, expect, it } from 'vitest';
import { DATA_INFO } from './info';
import { dataViews } from './views';

describe('DATA_INFO', () => {
  it('menjelaskan setiap tab Data, tanpa sisa', () => {
    expect(Object.keys(DATA_INFO).sort()).toEqual(dataViews.map((view) => view.key).sort());
  });
});
