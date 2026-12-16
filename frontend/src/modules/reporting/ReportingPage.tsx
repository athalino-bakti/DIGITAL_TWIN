import { useEffect, useState } from 'react';
import { listDssScenarios } from '../dss/scenario/api';
import type { DssScenario } from '../dss/scenario/types';
import { loadReport } from './reportData';
import type { ReportData } from './reportData';
import { ReportPreview } from './ReportPreview';
import './reporting.css';
import type { ExportMode } from './reportPdf';

const message = (e: unknown) => e instanceof Error ? e.message : 'Data gagal dimuat.';
export function ReportingPage() {
  const [exportMode, setExportMode] = useState<ExportMode>('summary');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');
  const [entries, setEntries] = useState<DssScenario[]>([]);
  const [selected, setSelected] = useState('');
  const [revision, setRevision] = useState(0);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reportError, setReportError] = useState('');
  const [data, setData] = useState<ReportData | null>(null);
  const entry = entries.find(e => String(e.scenario.scenario_id) === selected);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError(''); setEntries([]); setSelected(''); setData(null);
    listDssScenarios(controller.signal).then(items => { if (!controller.signal.aborted) setEntries(items); }).catch(e => { if (!controller.signal.aborted) setError(message(e)); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [revision]);
  useEffect(() => {
    const controller = new AbortController();
    setData(null); setReportError(''); setExportError(''); setBusy(false);
    if (entry && !entry.is_stale) {
      setBusy(true);
      loadReport(entry, controller.signal).then(value => { if (!controller.signal.aborted) setData(value); }).catch(e => { if (!controller.signal.aborted) setReportError(message(e)); }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    }
    return () => controller.abort();
  }, [entry, retry]);
  async function exportPdf() {
    if (!data || exporting || busy || loading || !entry || data.result.run_id !== entry.run_id) return;
    setExporting(true);
    setExportError('');
    try {
      const { downloadReportPdf } = await import('./reportPdf');
      downloadReportPdf(data, exportMode);
    } catch (error) {
      setExportError(message(error));
    } finally {
      setExporting(false);
    }
  }
  const ready = !!(data && !busy && !loading && entry && data.result.run_id === entry.run_id);
  return <div className="report-page">
    <section className="module-panel report-panel report-settings">
      <div className="report-heading">
        <h2>Konfigurasi laporan</h2>
        <div className="report-actions">
          <button type="button" className="button button-ghost" disabled={loading || exporting} onClick={() => setRevision(n => n + 1)}>Muat ulang daftar</button>
          {entry && <button type="button" className="button button-ghost" disabled={busy || exporting || entry.is_stale} onClick={() => { setData(null); setRetry(n => n + 1); }}>Muat ulang laporan</button>}
        </div>
      </div>
      <div className="report-controls">
        <div className="report-field">
          <label htmlFor="report-scenario">Skenario</label>
          <select id="report-scenario" value={selected} disabled={loading || exporting || !entries.length} onChange={e => { setData(null); setReportError(''); setExportError(''); setSelected(e.target.value); }}>
            <option value="">{loading ? 'Memuat skenario…' : 'Pilih skenario tersimpan…'}</option>
            {entries.map(e => <option key={e.scenario.scenario_id} value={e.scenario.scenario_id} disabled={e.is_stale}>{e.scenario.name} · Run #{e.run_id}{e.is_stale ? ' (perlu simulasi ulang)' : ''}</option>)}
          </select>
        </div>
        <div className="report-field">
          <label htmlFor="report-export-mode">Jenis laporan</label>
          <select id="report-export-mode" value={exportMode} disabled={!ready || exporting} onChange={e => setExportMode(e.target.value === 'full' ? 'full' : 'summary')}>
            <option value="summary">Laporan ringkas</option>
            <option value="full">Laporan lengkap</option>
          </select>
        </div>
        <button type="button" className="button" disabled={!ready || exporting} onClick={exportPdf}>{exporting ? 'Membuat PDF…' : 'Export PDF'}</button>
      </div>
      {error && <p role="alert" className="report-error">{error}</p>}
      {!loading && !error && !entries.length && <p>Belum ada hasil simulasi tersimpan. Gunakan Run and Save pada modul Simulasi.</p>}
      {entry ? <p className="report-meta">Run #{entry.run_id} · Snapshot #{entry.scenario.snapshot_id} · {entry.scenario.data_source === 'synthetic' ? 'Data sintetis' : 'Data aktual'}</p> : <p>Pilih skenario dengan hasil simulasi tersimpan.</p>}
      {exportError && <p role="alert" className="report-error">{exportError}</p>}
    </section>
    {entry && <section className="module-panel report-panel report-preview-panel" aria-live="polite">
      <div className="report-heading"><h2>Preview laporan</h2><p>PDF A4 · Unduh langsung ke perangkat</p></div>
      {busy && <p role="status">Memuat hasil simulasi dan rekomendasi…</p>}
      {reportError && <p role="alert" className="report-error">{reportError}</p>}
      {entry.is_stale && <p role="alert">Skenario perlu disimulasikan ulang.</p>}
      {ready && data && <div className="report-preview-stage"><ReportPreview data={data} exportMode={exportMode} /></div>}
    </section>}
  </div>;
}
export default ReportingPage;
