import { useEffect, useRef, useState, type ChangeEvent } from 'react';
import { NavLink } from 'react-router-dom';
import { PERM } from '../../../shared/auth/permissions';
import { useCan } from '../../../shared/auth/usePermission';
import { useProjectScope, withProject } from '../projectScope';
import { listProjects, type Project } from '../projects/api';
import {
  ATTRIBUTE_LABEL,
  PLAN_ATTRIBUTES,
  REQUIRED_ATTRIBUTES,
  checkFile,
  chooseColumn,
  etlConflictCounts,
  etlErrorMessage,
  etlTaskCounts,
  fileHeaders,
  previewAttributes,
  fileProjectMismatch,
  projectFromFileName,
  readyToImport,
  runEtl,
  uploadErrorMessage,
  uploadProjectPlan,
  type ColumnOverrides,
  type EtlReport,
  type PlanAttribute,
  type ProjectPlanResult,
} from './projectPlan';

type Busy = 'checking' | 'saving' | null;
type Etl = { busy: boolean; report: EtlReport | null; error: string | null };
const NO_ETL: Etl = { busy: false, report: null, error: null };
const FROM_FILE = '';
const UNMAPPED = '';

/**
 * Unggah Project Plan CSV/XLSX (DIG-115, story DIG-25): pilih berkas, lihat pratinjau dan
 * pemetaan kolom hasil dry run, ubah pemetaan bila perlu, lalu simpan ke staging_project_plan.
 * Normalisasi dan load ke D-05/D-06 dikerjakan ETL DIG-29. Setelah impor tersimpan, ETL proyek itu
 * dijalankan dengan tombol di notice impor (DIG-249), tidak otomatis (keputusan Davi 24 Nov).
 */
export function ProjectPlanImportPanel() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  // Proyek yang dipilih di atas tab jadi tujuan awal impor; tetap bisa diganti di sini.
  const [scopeProjectId] = useProjectScope();
  const [projectId, setProjectId] = useState(scopeProjectId || FROM_FILE);
  // Proyek dari pilihan di atas tab hanya bawaan; begitu diganti manual di sini, pilihan itu dipakai apa adanya.
  const [projectTouched, setProjectTouched] = useState(false);
  const [file, setFile] = useState<File | null>(null);

  // Tujuan impor ikut proyek di atas tab selama belum ada berkas dan belum diganti manual di form.
  // Bila berkas sudah dipilih, form (pratinjau, pemetaan, sheet) dibiarkan; selisih tujuan
  // sudah diberitahukan lewat peringatan fileProjectMismatch (review PR #69).
  useEffect(() => {
    if (!file && !projectTouched) setProjectId(scopeProjectId || FROM_FILE);
  }, [scopeProjectId, file, projectTouched]);
  const [sheet, setSheet] = useState<string | null>(null);
  const [overrides, setOverrides] = useState<ColumnOverrides>({});
  const [preview, setPreview] = useState<ProjectPlanResult | null>(null);
  const [saved, setSaved] = useState<ProjectPlanResult | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [etl, setEtl] = useState<Etl>(NO_ETL);
  const canResolveConflicts = useCan(PERM.masterDataWrite);
  const input = useRef<HTMLInputElement>(null);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    listProjects(controller.signal).then(setProjects).catch(() => setProjects([]));
    return () => { controller.abort(); pending.current?.abort(); };
  }, []);

  async function check(next: { file: File; projectId: string; sheet: string | null; overrides: ColumnOverrides }) {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy('checking');
    setError(null);
    try {
      const result = await uploadProjectPlan({ ...next, dryRun: true }, controller.signal);
      setPreview(result);
      setSheet(result.sheet_name);
    } catch (failure) {
      if (failure instanceof DOMException && failure.name === 'AbortError') return;
      setPreview(null);
      setError(uploadErrorMessage(failure));
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(null); }
    }
  }

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0] ?? null;
    setSaved(null);
    setEtl(NO_ETL);
    setPreview(null);
    setOverrides({});
    setSheet(null);
    setFile(null);
    setError(null);
    if (!chosen) return;
    const problem = checkFile(chosen);
    if (problem) { setError(problem); return; }
    // Nama berkas yang memuat PRJ menang atas bawaan dari pilihan di atas tab, seperti sebelum DIG-229.
    const target = projectFromFileName(chosen.name) && !projectTouched ? FROM_FILE : projectId;
    if (target !== projectId) setProjectId(target);
    if (!target && !projectFromFileName(chosen.name)) {
      setError('Pilih proyek, atau beri nama berkas berpola project_plan_PRJ-xxx.');
    }
    setFile(chosen);
    if (target || projectFromFileName(chosen.name)) void check({ file: chosen, projectId: target, sheet: null, overrides: {} });
  }

  function changeProject(value: string) {
    setProjectId(value);
    setProjectTouched(true);
    setSaved(null);
    setEtl(NO_ETL);
    if (file && (value || projectFromFileName(file.name))) void check({ file, projectId: value, sheet, overrides });
    else if (file) { setPreview(null); setError('Pilih proyek, atau beri nama berkas berpola project_plan_PRJ-xxx.'); }
  }

  function changeSheet(value: string) {
    if (!file) return;
    // Sheet lain berarti judul kolom lain, jadi pemetaan manual dimulai ulang.
    setOverrides({});
    void check({ file, projectId, sheet: value, overrides: {} });
  }

  function changeColumn(header: string, value: string) {
    if (!file || !preview) return;
    const next = chooseColumn(overrides, preview.mapping, header, value === UNMAPPED ? null : (value as PlanAttribute));
    setOverrides(next);
    void check({ file, projectId, sheet, overrides: next });
  }

  function resetColumns() {
    if (!file) return;
    setOverrides({});
    void check({ file, projectId, sheet, overrides: {} });
  }

  async function save() {
    if (!file || !readyToImport(preview)) return;
    setBusy('saving');
    setError(null);
    try {
      const result = await uploadProjectPlan({ file, projectId, sheet, overrides, dryRun: false });
      setSaved(result);
      setEtl(NO_ETL);
      setPreview(null);
      setFile(null);
      setOverrides({});
      if (input.current) input.current.value = '';
    } catch (failure) {
      setError(uploadErrorMessage(failure));
    } finally {
      setBusy(null);
    }
  }

  async function startEtl() {
    if (!saved || etl.busy) return;
    setEtl({ busy: true, report: null, error: null });
    try {
      const [report] = await runEtl(saved.project_id);
      setEtl({ busy: false, report, error: null });
    } catch (failure) {
      setEtl({ busy: false, report: null, error: etlErrorMessage(failure) });
    }
  }

  function closeSaved() {
    setSaved(null);
    setEtl(NO_ETL);
  }

  const etlCounts = etl.report ? etlTaskCounts(etl.report) : null;
  const etlConflicts = etl.report ? etlConflictCounts(etl.report) : null;
  const headers = preview ? fileHeaders(preview) : [];
  const columns = preview ? previewAttributes(preview.mapping) : [];
  const projectName = (id: string) => projects?.find((item) => item.project_id === id)?.project_name;
  const mismatch = file ? fileProjectMismatch(projectId, file.name) : null;

  return (
    <section className="module-panel" aria-labelledby="plan-import-title">
      <div className="panel-heading">
        <div>
          <h2 id="plan-import-title">Impor Project Plan</h2>
          <p className="panel-subtitle">Unggah Project Plan CSV (UTF-8) atau XLSX ke staging. Periksa pratinjau dan pemetaan kolom sebelum menyimpan. Setelah impor tersimpan, jalankan ETL untuk memuatnya ke D-05 dan D-06.</p>
        </div>
      </div>

      {saved && (
        <p className="inline-notice success" role="status">
          <span><strong>{saved.rows_written ?? saved.total_rows} baris</strong> dari {saved.file_name} tersimpan di staging untuk {saved.project_id} (job {saved.job_id}).</span>
          <span>
            {!etl.report && (
              <button type="button" className="button" disabled={etl.busy} onClick={startEtl}>
                {etl.busy ? 'Menjalankan ETL…' : `Jalankan ETL untuk ${saved.project_id}`}
              </button>
            )}{' '}
            <button type="button" className="link-button" disabled={etl.busy} onClick={closeSaved}>Tutup</button>
          </span>
        </p>
      )}
      {etl.error && <p className="inline-notice danger" role="alert">ETL gagal: {etl.error}</p>}
      {etl.report && etlCounts && etlConflicts && (
        <div className="inline-notice success" role="status">
          <div>
            <p>
              <strong>ETL {etl.report.project_id} selesai</strong>: {etl.report.plan_rows} baris Project Plan.
              Task: {etlCounts.inserted} ditambah, {etlCounts.updated} diperbarui, {etlCounts.unchanged} tidak berubah, {etlCounts.rejected} ditolak.
              Dependency ditolak: {etlCounts.rejectedDependencies}. {etl.report.problem_count} masalah, {etlConflicts.task} konflik task, {etlConflicts.assignment} konflik penugasan.
            </p>
            <p>ETL tidak membentuk ulang event log; bentuk ulang di tab Pemetaan Trello bila perlu.</p>
            <p>
              <NavLink to={withProject('/data/kualitas', etl.report.project_id)}>Buka Kualitas data</NavLink>
              {etlConflicts.task > 0 && canResolveConflicts && <> · <NavLink to={withProject('/data/konflik', etl.report.project_id)}>Buka Konflik impor</NavLink></>}
            </p>
          </div>
        </div>
      )}

      <div className="plan-import-form field-row">
        <label className="field" htmlFor="plan-import-project">
          <span>Proyek</span>
          <select id="plan-import-project" value={projectId} disabled={busy !== null} onChange={(event) => changeProject(event.target.value)}>
            <option value={FROM_FILE}>Ambil dari nama berkas (project_plan_PRJ-xxx)</option>
            {(projects ?? []).map((item) => <option key={item.project_id} value={item.project_id}>{item.project_id} · {item.project_name}</option>)}
          </select>
        </label>
        <label className="field" htmlFor="plan-import-file">
          <span>Berkas Project Plan <small>.csv atau .xlsx, maks. 5 MB</small></span>
          <input ref={input} id="plan-import-file" type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" disabled={busy === 'saving'} onChange={choose} />
        </label>
        {preview && preview.sheets.length > 1 && (
          <label className="field" htmlFor="plan-import-sheet">
            <span>Sheet</span>
            <select id="plan-import-sheet" value={sheet ?? ''} disabled={busy !== null} onChange={(event) => changeSheet(event.target.value)}>
              {preview.sheets.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
        )}
      </div>

      {error && <p className="inline-notice danger" role="alert">{error}</p>}
      {busy === 'checking' && <p className="plan-import-status field-hint" role="status">Memeriksa {file?.name}…</p>}

      {!preview && !error && busy === null && !saved && (
        <div className="empty-state compact">
          <h3>Belum ada berkas</h3>
          <p>Kolom wajib: kode task dan nama task. Judul kolom templat (Kode, Task, PIC, Mulai Rencana, dan seterusnya) dikenali otomatis; kolom lain tetap disimpan di raw.</p>
        </div>
      )}

      {preview && (
        <>
          <div className="plan-import-summary">
            {preview.errors.length === 0
              ? <p className={preview.total_rows ? 'import-summary ok' : 'form-alert'} role="status">
                  {preview.total_rows
                    ? <><strong>{preview.total_rows} baris siap diimpor</strong> ke {preview.project_id}{projectName(preview.project_id) ? ` (${projectName(preview.project_id)})` : ''}{preview.project_id_source === 'file_name' ? ', proyek dari nama berkas' : ''}.</>
                    : 'Berkas tidak berisi baris data.'}
                </p>
              : <div className="form-alert" role="alert">
                  <p>Berkas belum bisa diimpor. Tidak ada data yang disimpan.</p>
                  <ul>{preview.errors.map((item, index) => <li key={index}>{item.message}</li>)}</ul>
                </div>}
            <p className="field-hint">
              {preview.file_type.toUpperCase()}
              {preview.delimiter && <> · pemisah <span className="text-data">{preview.delimiter}</span></>}
              {preview.sheet_name && <> · sheet {preview.sheet_name}</>}
              {preview.skipped_blank_rows.length > 0 && <> · {preview.skipped_blank_rows.length} baris kosong dilewati (baris {preview.skipped_blank_rows.slice(0, 5).join(', ')}{preview.skipped_blank_rows.length > 5 ? ', …' : ''})</>}
            </p>
            {mismatch && (
              <p className="inline-notice warning plan-import-warning" role="status">Nama berkas memuat {mismatch}, tetapi proyek tujuan {preview.project_id}. Data akan diimpor ke {preview.project_id}. Pilih "Ambil dari nama berkas" bila seharusnya ke {mismatch}.</p>
            )}
            {preview.same_file_job_id !== null && (
              <p className="inline-notice warning plan-import-warning" role="status">Berkas yang sama persis sudah pernah diimpor untuk {preview.project_id} (job {preview.same_file_job_id}). Mengimpor lagi akan membuat batch staging baru.</p>
            )}
            {preview.missing_optional.length > 0 && (
              <p className="field-hint">Kolom opsional tidak ada di berkas: {preview.missing_optional.map((item) => ATTRIBUTE_LABEL[item]).join(', ')}.</p>
            )}
          </div>

          <div className="panel-toolbar">
            <h3 className="plan-import-subtitle">Pemetaan kolom</h3>
            {Object.keys(overrides).length > 0 && <button type="button" className="button button-ghost" disabled={busy !== null} onClick={resetColumns}>Kembalikan pemetaan otomatis</button>}
          </div>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr><th scope="col">Kolom di berkas</th><th scope="col">Atribut staging</th><th scope="col">Contoh isi</th></tr>
              </thead>
              <tbody>
                {headers.map((header) => {
                  const attribute = preview.mapping[header] ?? null;
                  const sample = attribute ? preview.preview_rows.find((row) => row.values[attribute])?.values[attribute] : null;
                  return (
                    <tr key={header}>
                      <td className="text-data">{header}{preview.typed_cells[header] ? <small className="cell-sub"> {preview.typed_cells[header]} sel bertipe</small> : null}</td>
                      <td>
                        <select className="toolbar-select" aria-label={`Atribut untuk kolom ${header}`} value={attribute ?? UNMAPPED} disabled={busy !== null} onChange={(event) => changeColumn(header, event.target.value)}>
                          <option value={UNMAPPED}>Tidak dipetakan (simpan di raw)</option>
                          {PLAN_ATTRIBUTES.map((item) => (
                            <option key={item} value={item}>{ATTRIBUTE_LABEL[item]} ({item}){REQUIRED_ATTRIBUTES.includes(item) ? ' · wajib' : ''}</option>
                          ))}
                        </select>
                      </td>
                      <td className="text-data">{sample ?? (attribute ? '' : '—')}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {preview.preview_rows.length > 0 && (
            <>
              <div className="panel-toolbar">
                <h3 className="plan-import-subtitle">Pratinjau {preview.preview_rows.length} dari {preview.total_rows} baris</h3>
              </div>
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col" className="num">Baris</th>
                      {columns.map((item) => <th key={item} scope="col">{ATTRIBUTE_LABEL[item]}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.preview_rows.map((row) => (
                      <tr key={row.row}>
                        <td className="num">{row.row}</td>
                        {columns.map((item) => <td key={item} className="nowrap">{row.values[item] ?? ''}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <div className="plan-import-actions">
            <p className="field-hint">Nilai disimpan apa adanya. Format tanggal, PIC, dan dependency diperiksa saat validasi dan ETL.</p>
            <button type="button" className="button" disabled={!readyToImport(preview) || busy !== null} onClick={save}>
              {busy === 'saving' ? 'Mengimpor…' : `Impor ${preview.total_rows} baris ke staging`}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
