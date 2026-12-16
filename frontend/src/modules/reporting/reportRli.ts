import type { MemberResult } from '../simulasi/simulationTypes';

export const rliNumber = (v: number | null | undefined) => v == null ? '-' : new Intl.NumberFormat('id-ID', { minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(v);
export const rliLegend = ' - = tidak tersedia/tidak bekerja; 0 = tanpa beban; rendah < 0,50; sedang 0,50–< 0,80; penuh ≥ 0,80; ! = overload menurut backend.';
export const rliStatusNote = 'Ringkasan status mencakup seluruh 11 indikator backend, termasuk RLI agregat untuk penilaian. Tabel menampilkan 10 indikator lainnya; RLI simulasi disajikan per anggota.';
export function rliColor(v: number | null | undefined, overloaded: boolean): [number, number, number] {
  return v == null ? [247,248,250] : overloaded ? [252,221,225] : v === 0 ? [237,240,242] : v < .5 ? [226,240,231] : v < .8 ? [184,220,202] : [247,228,182];
}
export function rliBlocks(members: MemberResult[]) {
  const weeks = [...new Set(members.flatMap(m => m.periods.map(p => p.period_start)))].sort();
  return Array.from({ length: Math.ceil(weeks.length / 5) }, (_, i) => {
    const dates = weeks.slice(i * 5, i * 5 + 5);
    const rows = members.flatMap(m => ([false, true] as const).map(scenario => ({
      name: m.resource_name, id: m.resource_id, condition: scenario ? 'Skenario' : 'Baseline',
      cells: dates.map(date => {
        const p = m.periods.find(p => p.period_start === date);
        const value = scenario ? p?.scenario_rli : p?.baseline_rli;
        const overloaded = (scenario ? p?.overloaded : p?.baseline_overloaded) ?? false;
        return { text: rliNumber(value) + (overloaded && value != null ? ' !' : ''), color: rliColor(value, overloaded) };
      }),
    })));
    return { dates, rows };
  });
}
