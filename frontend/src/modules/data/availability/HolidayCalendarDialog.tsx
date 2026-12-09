import { useEffect, useRef, useState } from 'react';
import { ApiError } from '../../../shared/api/client';
import { addHolidays, previewHolidayCalendar, type CalendarHoliday, type HolidayBatchResult } from './api';
import { formatLong } from './dates';

type Props = { year: number; onSaved: (result: HolidayBatchResult) => void; onClose: () => void };

// 502 dan 503 dari endpoint ini membawa pesan sendiri (kunci belum diisi atau Google menolak).
const messageOf = (error: unknown) => (error instanceof ApiError && error.issues.length ? error.message : 'API belum terhubung. Periksa koneksi lalu coba lagi.');

/** Tinjau hari libur dari Google Calendar, lalu simpan yang dicentang (DIG-236). */
export function HolidayCalendarDialog({ year, onSaved, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [items, setItems] = useState<CalendarHoliday[] | null>(null);
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => { dialog.current?.showModal(); }, []);

  useEffect(() => {
    const controller = new AbortController();
    previewHolidayCalendar(year, controller.signal)
      .then((found) => {
        setItems(found);
        setChosen(new Set(found.filter((item) => item.is_national && item.recorded_name === null).map((item) => item.holiday_date)));
      })
      .catch((reason: unknown) => { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError(messageOf(reason)); });
    return () => controller.abort();
  }, [year]);

  const toggle = (day: string) => setChosen((current) => { const next = new Set(current); if (next.has(day)) next.delete(day); else next.add(day); return next; });

  async function save() {
    if (!items) return;
    setSaving(true);
    setError(null);
    try {
      onSaved(await addHolidays(items.filter((item) => chosen.has(item.holiday_date)).map(({ holiday_date, holiday_name }) => ({ holiday_date, holiday_name }))));
    } catch (reason) {
      setError(messageOf(reason));
      setSaving(false);
    }
  }

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="holiday-calendar-title" onCancel={(event) => { event.preventDefault(); if (!saving) onClose(); }}>
      <div className="dialog-heading">
        <h2 id="holiday-calendar-title">Hari libur {year} dari Google Calendar</h2>
        <p className="text-body-sm text-muted">Cocokkan dengan SKB tiga menteri sebelum menyimpan. Tanggal yang sudah tercatat tidak diubah.</p>
      </div>
      <div className="dialog-body">
        {error && <p className="form-alert" role="alert">{error}</p>}
        {!items && !error && <p>Mengambil dari Google Calendar…</p>}
        {items?.length === 0 && <p>Google Calendar belum punya hari libur untuk {year}.</p>}
        {items && items.length > 0 && (
          <ul className="holiday-pick">
            {items.map((item) => (
              <li key={item.holiday_date}>
                <label className="checkbox">
                  <input type="checkbox" checked={item.recorded_name !== null || chosen.has(item.holiday_date)} disabled={item.recorded_name !== null || saving} onChange={() => toggle(item.holiday_date)} />
                  <span>
                    {item.holiday_name}
                    <span className="cell-sub">{formatLong(item.holiday_date)}{item.is_weekend && ' · akhir pekan'}{!item.is_national && ' · perayaan, bukan hari libur'}{item.recorded_name !== null && ` · sudah tercatat: ${item.recorded_name}`}</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="dialog-actions">
        <button type="button" className="button button-ghost" onClick={onClose} disabled={saving}>Batal</button>
        <button type="button" className="button" onClick={save} disabled={saving || chosen.size === 0}>{saving ? 'Menyimpan…' : `Simpan ${chosen.size} hari libur`}</button>
      </div>
    </dialog>
  );
}
