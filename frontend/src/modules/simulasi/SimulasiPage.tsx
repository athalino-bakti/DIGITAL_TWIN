import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { createScenario, deleteScenario, duplicateScenario, getBaseline, getBaselineById, getScenario, listScenarios, listSituations, rebaseScenario, saveScenario, updateScenario, } from './api';
import type { Baseline, Scenario, ScenarioSummary, SituationInfo, } from './types';
import { ApiError } from '../../shared/api/client';
import { Button, ConfirmDialog } from '../../shared/ui';
import { ScenarioForm, type Draft } from './ScenarioForm';
import { createInitialParameters, serializeParameters, SITUATION_ORDER, upgradeParameters, getFieldLabel, getValueLabel, } from './situations';
import { mapParameterErrors, mapApiErrors, type FieldErrors, } from './validation';
import './simulasi.css';
import { withOriginalTaskEstimate } from './baselineOptions';
import { SimulationRunDialog } from './SimulationRunDialog';
import { getRunPreview, runSimulation, getSimulationResult, } from './simulationApi';
import type { RunPreview, SimulationRunRequest, SimulationResult, } from './simulationTypes';
import { SimulationResultView, SimulationMetrics } from './SimulationResultView';
function formatRunValue(value: unknown, baseline: Baseline | null, fieldKey?: string): string {
    if (Array.isArray(value)) return value.length ? value.map(item => formatRunValue(item, baseline)).join(', ') : '—';
    if (value && typeof value === 'object') return Object.entries(value).map(([key, item]) => `${getFieldLabel(key)}: ${formatRunValue(item, baseline, key)}`).join(' · ');
    if (fieldKey === 'initial_capacity' && typeof value === 'number') return `${new Intl.NumberFormat('id-ID', { style: 'percent', maximumFractionDigits: 1 }).format(value)}`;
    if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
        const date = new Date(`${value}T00:00:00Z`);
        if (!Number.isNaN(date.getTime())) return new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(date);
    }
    if (typeof value === 'boolean') return value ? 'Ya' : 'Tidak';
    if (typeof value === 'string') return baseline?.resources.find(item => item.resource_id === value)?.resource_name ?? baseline?.roles.find(item => item.role_id === value)?.role_name ?? baseline?.projects.find(item => item.project_id === value)?.project_name ?? baseline?.tasks.find(item => item.task_id === value)?.task_name ?? getValueLabel(value);
    return value == null ? '—' : String(value);
}
function errorMessage(error: unknown): string {
    return error instanceof Error
        ? error.message
        : 'Terjadi kesalahan. Silakan coba kembali.';
}
function toDraft(scenario: Scenario): Draft {
    return {
        name: scenario.name,
        parameters: upgradeParameters(scenario.situation, structuredClone(scenario.parameters)),
    };
}
function sourceLabel(source: string): string {
    return source === 'synthetic' ? 'Sintetis' : 'Aktual';
}
/** "Snapshot #3 (per 2026-12-01)"; snapshot lama tanpa as_of hanya nomornya. */
function snapshotLabel(snapshotId: number, asOf: string | null | undefined): string {
    return asOf ? `Snapshot #${snapshotId} (per ${asOf})` : `Snapshot #${snapshotId}`;
}
export function SimulasiPage() {
    const navigate = useNavigate();
    const location = useLocation();
    const returnState = location.state as { scenarioId?: number; draft?: Draft; rerun?: boolean; result?: SimulationResult } | null;
    const { scenarioId } = useParams();
    const resultMode = /\/result\/?$/.test(location.pathname);
    const [workloadRequest, setWorkloadRequest] = useState(0);
    const [workspaceRun, setWorkspaceRun] = useState<SimulationResult | null>(null);
    const [workspaceError, setWorkspaceError] = useState('');
    const [expanded, setExpanded] = useState(false);
    const [editing, setEditing] = useState(true);
    const [resultChanged, setResultChanged] = useState(false);
    useEffect(() => {
        setWorkspaceRun(null);
        setWorkspaceError('');
        setResultChanged(false);
        setEditing(true);
        setExpanded(false);
        if (!scenarioId) { setExpanded(false); return; }
        const controller = new AbortController();
        const id = Number(scenarioId);
        const initial = returnState?.result;
        if (initial?.scenario.scenario_id === id) { setWorkspaceRun(initial); setEditing(false); }
        else getSimulationResult(id, controller.signal).then(r => {
            if (!controller.signal.aborted) { setWorkspaceRun(r); setEditing(false); }
        }).catch(e => { if (!controller.signal.aborted) setWorkspaceError(e instanceof ApiError && e.status === 404 ? '' : errorMessage(e)); });
        return () => controller.abort();
    }, [resultMode, scenarioId, returnState]);
    const [confirmation, setConfirmation] = useState<null | {
        kind: 'delete';
    } | {
        kind: 'leave';
        action: () => void;
    }>(null);
    const [baseline, setBaseline] = useState<Baseline | null>(null);
    const [scenarioBaseline, setScenarioBaseline] = useState<Baseline | null>(null);
    const [situations, setSituations] = useState<SituationInfo[]>([]);
    const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
    const [selected, setSelected] = useState<Scenario | null>(null);
    const [rawDraft, setDraft] = useState<Draft | null>(null);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState<string | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [notice, setNotice] = useState<string | null>(null);
    const [errors, setErrors] = useState<FieldErrors>({});
    const [draftDirty, setDirty] = useState(false);
    const draft = useMemo(() => {
        if (!rawDraft || !scenarioBaseline || !selected) return rawDraft;
        const parameters = withOriginalTaskEstimate(
            scenarioBaseline, selected.situation, rawDraft.parameters,
        );
        return parameters === rawDraft.parameters ? rawDraft : { ...rawDraft, parameters };
    }, [rawDraft, scenarioBaseline, selected]);
    const dirty = draftDirty || draft !== rawDraft;
    const [showSituations, setShowSituations] = useState(true);
    const [search, setSearch] = useState('');
    const [entryMode, setEntryMode] = useState<'new' | 'saved'>('new');
    const [reloadKey, setReloadKey] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        async function load() {
            setLoading(true);
            setLoadError(null);
            try {
                const [current, definitions, list] = await Promise.all([
                    getBaseline(controller.signal).catch((err: unknown) => {
                        if (err instanceof ApiError &&
                            (err.status === 404 || err.status === 409)) {
                            return null;
                        }
                        throw err;
                    }),
                    listSituations(controller.signal),
                    listScenarios({}, controller.signal),
                ]);
                if (controller.signal.aborted)
                    return;
                setBaseline(current);
                setSituations(definitions);
                setScenarios(list);
            }
            catch (err) {
                if (!controller.signal.aborted) {
                    setLoadError(errorMessage(err));
                }
            }
            finally {
                if (!controller.signal.aborted) {
                    setLoading(false);
                }
            }
        }
        void load();
        return () => controller.abort();
    }, [reloadKey]);
    const [runDialogOpen, setRunDialogOpen] = useState(false);
    const [runPreview, setRunPreview] = useState<RunPreview | null>(null);
    const [previewLoading, setPreviewLoading] = useState(false);
    const [runError, setRunError] = useState<string | null>(null);
    const [rerunRequested, setRerunRequested] = useState(false);
    const activeSituation = situations.find((item) => item.situation === selected?.situation);
    const displayedBaseline = scenarioBaseline ?? baseline;
    const orderedSituations = [...situations].sort((a, b) => SITUATION_ORDER.indexOf(a.situation) -
        SITUATION_ORDER.indexOf(b.situation));
    const filteredScenarios = scenarios.filter((scenario) => {
        const query = search.trim().toLowerCase();
        const label = situations.find((item) => item.situation === scenario.situation)?.label ?? scenario.situation;
        return `${scenario.name} ${label} ${scenario.status}`
            .toLowerCase()
            .includes(query);
    });
    function syncScenario(scenario: Scenario) {
        setScenarios((previous) => [
            scenario,
            ...previous.filter((item) => item.scenario_id !== scenario.scenario_id),
        ]);
        setSelected(scenario);
        setDraft(toDraft(scenario));
        setDirty(false);
    }
    function confirmLeave(action: () => void) {
        if (dirty)
            setConfirmation({ kind: 'leave', action });
        else
            action();
    }
    useEffect(() => {
        if (loading || loadError || busy)
            return;
        if (!scenarioId) {
            if (selected) {
                setSelected(null);
                setScenarioBaseline(null);
                setDraft(null);
                setDirty(false);
                setErrors({});
                setShowSituations(true);
            }
            return;
        }
        const id = Number(scenarioId);
        if (!/^\d+$/.test(scenarioId) || !Number.isSafeInteger(id) || id < 1) {
            navigate('/simulasi', { replace: true });
            return;
        }
        if (selected?.scenario_id === id)
            return;
        const controller = new AbortController();
        setShowSituations(false);
        setError(null);
        setNotice(null);
        setSelected(null);
        setDraft(null);
        setScenarioBaseline(null);
        setDirty(false);
        setErrors({});
        void (async () => {
            try {
                const scenario = await getScenario(id, controller.signal);
                const snapshot = baseline?.snapshot_id === scenario.snapshot_id
                    ? baseline : await getBaselineById(scenario.snapshot_id, controller.signal);
                if (controller.signal.aborted)
                    return;
                syncScenario(scenario);
                setScenarioBaseline(snapshot);
                setErrors(scenario.status === 'draft' ? {} : mapParameterErrors(scenario.parameter_errors));
                if (returnState?.scenarioId === id || returnState?.result?.scenario.scenario_id === id) {
                    if (returnState.draft) {
                        setDraft(structuredClone(returnState.draft));
                        setDirty(true);
                        setErrors({});
                    }
                    setRerunRequested(Boolean(returnState.rerun));
                    if (!resultMode) navigate(location.pathname, { replace: true, state: null });
                }
            }
            catch (err) {
                if (controller.signal.aborted)
                    return;
                setError(errorMessage(err));
                setShowSituations(true);
                navigate('/simulasi', { replace: true });
            }
        })();
        return () => controller.abort();
    }, [scenarioId, loading, loadError, busy, baseline, selected?.scenario_id, navigate, location.pathname, returnState, resultMode]);
    useEffect(() => {
        if (!dirty)
            return;
        const warn = (event: BeforeUnloadEvent) => {
            event.preventDefault();
            event.returnValue = '';
        };
        window.addEventListener('beforeunload', warn);
        return () => window.removeEventListener('beforeunload', warn);
    }, [dirty]);
    async function act(action: string, callback: () => Promise<void>) {
        setBusy(action);
        setError(null);
        setNotice(null);
        try {
            await callback();
        }
        catch (err) {
            if (err instanceof ApiError && err.status === 422) {
                setErrors(mapApiErrors(err.issues));
            }
            setError(errorMessage(err));
            setConfirmation(null);
        }
        finally {
            setBusy(null);
        }
    }
    function startNew() {
        confirmLeave(() => {
            setError(null);
            setNotice(null);
            navigate('/simulasi');
        });
    }
    async function handleCreate(situation: SituationInfo) {
        if (!baseline || busy)
            return;
        await act('create', async () => {
            const parameters = createInitialParameters(situation.parameters_schema);
            const scenario = await createScenario({
                name: `Skenario ${situation.label}`,
                situation: situation.situation,
                snapshot_id: baseline.snapshot_id,
                parameters: serializeParameters(parameters),
            });
            syncScenario(scenario);
            setDraft({
                name: scenario.name,
                parameters: {
                    ...parameters,
                    ...scenario.parameters,
                },
            });
            setScenarioBaseline(baseline);
            setErrors({});
            setShowSituations(false);
            setNotice('Draft skenario berhasil dibuat.');
            navigate(`/simulasi/${scenario.scenario_id}`);
        });
    }
    function handleSelect(id: number) {
        if (busy || selected?.scenario_id === id)
            return;
        confirmLeave(() => navigate(`/simulasi/${id}`));
    }
    function handleDraftChange(next: Draft) {
        setResultChanged(true);
        setDraft(next);
        setDirty(true);
        setErrors({});
        setNotice(null);
    }
    async function handleSave() {
        if (!selected || !draft || busy)
            return;
        if (!draft.name.trim()) {
            setErrors({
                name: ['Nama skenario wajib diisi.'],
            });
            return;
        }
        await act('save', async () => {
            setErrors({});
            setResultChanged(true);
            const updated = await updateScenario(selected.scenario_id, {
                name: draft.name.trim(),
                parameters: serializeParameters(draft.parameters),
            });
            syncScenario(updated);
            if (updated.parameter_errors.length > 0) {
                setErrors(mapParameterErrors(updated.parameter_errors));
                setError('Periksa kembali parameter yang belum valid.');
                return;
            }
            const saved = await saveScenario(updated.scenario_id);
            syncScenario(saved);
            setErrors({});
            setNotice('Skenario berhasil disimpan.');
        });
    }
    async function handleDuplicate() {
        if (!selected || busy)
            return;
        confirmLeave(() => {
            void act('duplicate', async () => {
                const copy = await duplicateScenario(selected.scenario_id);
                syncScenario(copy);
                setErrors({});
                setNotice('Skenario berhasil diduplikat.');
                navigate(`/simulasi/${copy.scenario_id}`);
            });
        });
    }
    async function handleRebase() {
        if (!selected || busy)
            return;
        confirmLeave(() => {
            void act('rebase', async () => {
                const moved = await rebaseScenario(selected.scenario_id);
                const snapshot = baseline?.snapshot_id === moved.snapshot_id
                    ? baseline : await getBaselineById(moved.snapshot_id);
                syncScenario(moved);
                setScenarioBaseline(snapshot);
                setErrors(mapParameterErrors(moved.parameter_errors));
                setNotice(moved.parameter_errors.length > 0
                    ? `Skenario disalin ke baseline snapshot #${moved.snapshot_id}. Perbarui field yang ditandai sebelum menyimpan; skenario asal tetap ada.`
                    : `Skenario disalin ke baseline snapshot #${moved.snapshot_id} dan siap disimpan; skenario asal tetap ada.`);
                navigate(`/simulasi/${moved.scenario_id}`);
            });
        });
    }
    async function handleOpenRunDialog() {
        if (!selected || !draft || busy || previewLoading)
            return;
        if (!draft.name.trim()) {
            setErrors({
                name: ['Nama skenario wajib diisi.'],
            });
            return;
        }
        setRunDialogOpen(true);
        setRunPreview(null);
        setRunError(null);
        setPreviewLoading(true);
        try {
            const preview = await getRunPreview(selected.scenario_id);
            setRunPreview(preview);
        }
        catch (err) {
            setRunError(errorMessage(err));
        }
        finally {
            setPreviewLoading(false);
        }
    }
    useEffect(() => {
        if (!rerunRequested || !selected || !draft || busy || previewLoading) return;
        setRerunRequested(false);
        void handleOpenRunDialog();
    }, [rerunRequested, selected, draft, busy, previewLoading]);
    async function handleViewLastResult() {
        if (!selected || busy) return;
        await act('result', async () => {
            const result = await getSimulationResult(selected.scenario_id);
            navigate(`/simulasi/${selected.scenario_id}/result`, {
                state: { result, draft: dirty && draft ? structuredClone(draft) : undefined },
            });
        });
    }
    async function handleRunSimulation(input: SimulationRunRequest) {
        if (!selected || !draft || busy)
            return;
        setBusy('run');
        setRunError(null);
        setError(null);
        setNotice(null);
        setErrors({});
        try {
            const result = await runSimulation(selected.scenario_id, {
                ...input,
                name: input.mode === 'run_and_save' ? draft.name.trim() : undefined,
                parameters: serializeParameters(draft.parameters),
            });
            setRunDialogOpen(false);
            if (result.saved) {
                // Server sudah menyimpan nama, parameter, dan status; samakan formulir dan daftar.
                syncScenario({
                    ...selected,
                    ...result.scenario,
                    latest_snapshot_id: selected.latest_snapshot_id,
                    parameters: result.parameters,
                    parameter_errors: [],
                });
            }
            const pendingDraft = !result.saved && dirty ? structuredClone(draft) : undefined;
            navigate(`/simulasi/${selected.scenario_id}/result`, {
                state: { result, draft: pendingDraft },
            });
        }
        catch (err) {
            if (err instanceof ApiError &&
                err.status === 422) {
                setErrors(mapApiErrors(err.issues));
                setError('Periksa kembali parameter simulasi yang belum valid.');
                setRunDialogOpen(false);
            }
            else {
                setRunError(errorMessage(err));
            }
        }
        finally {
            setBusy(null);
        }
    }
    async function handleDelete() {
        if (!selected || busy)
            return;
        await act('delete', async () => {
            await deleteScenario(selected.scenario_id);
            setScenarios((previous) => previous.filter((item) => item.scenario_id !== selected.scenario_id));
            setSelected(null);
            setScenarioBaseline(null);
            setDraft(null);
            setErrors({});
            setDirty(false);
            setShowSituations(true);
            setNotice('Skenario berhasil dihapus.');
            setConfirmation(null);
            navigate('/simulasi', { replace: true });
        });
    }
    if (loading) {
        return (<section className="module-panel">
        <div className="empty-state">
          <p>Memuat data skenario...</p>
        </div>
      </section>);
    }
    if (loadError) {
        return (<section className="module-panel">
        <div className="empty-state">
          <h3>Data tidak dapat dimuat</h3>
          <p>{loadError}</p>
          <Button variant="outline" onClick={() => setReloadKey((key) => key + 1)}>
            Coba lagi
          </Button>
        </div>
      </section>);
    }
    // Nama di formulir selalu terbaru; nama pada hasil berasal dari saat simulasi dijalankan.
    const activeName = draft?.name.trim() || workspaceRun?.scenario.name;
    const analysisMode = !!workspaceRun && !editing && !showSituations && workspaceRun.scenario.scenario_id === Number(scenarioId);
    return (<div className="sim-page">
      {displayedBaseline ? (<div className="sim-context">
          <span className="badge badge-accent">
            Sumber data: {sourceLabel(displayedBaseline.data_source)}
          </span>
          <span className="badge">
            {snapshotLabel(displayedBaseline.snapshot_id, displayedBaseline.as_of)}
          </span>
          <span className="badge">
            {displayedBaseline.projects.length} proyek
            {' · '}
            {displayedBaseline.resources.length} anggota
            {' · '}
            {displayedBaseline.tasks.length} task
          </span>
        </div>) : (<div className="notice notice-danger" role="alert">
          Baseline snapshot belum tersedia.
          Skenario baru belum dapat dibuat.
        </div>)}
      {notice && (<div className="sim-success-notice" role="status">
          {notice}
        </div>)}
      {error && (<div className="notice notice-danger" role="alert">
          {error}
        </div>)}
      {workspaceRun && <SimulationMetrics run={workspaceRun} onWorkload={()=>setWorkloadRequest(v=>v+1)}/>}
      <div className={`sim-layout sim-workspace sim-dashboard ${analysisMode ? 'sim-analysis' : ''} ${analysisMode && expanded ? 'sim-analysis-wide' : ''}`}>
        {!analysisMode && (showSituations ? (<section className="module-panel sim-entry" aria-label="Konfigurasi skenario">
            <div className="panel-heading"><h2>Konfigurasi skenario</h2></div>
            <div className="sim-entry-body">
              <div className="sim-entry-switch" role="group" aria-label="Mode konfigurasi">
                <button type="button" aria-pressed={entryMode === 'new'} disabled={busy !== null} onClick={() => setEntryMode('new')}>Buat skenario baru</button>
                <button type="button" aria-pressed={entryMode === 'saved'} disabled={busy !== null} onClick={() => setEntryMode('saved')}>Skenario tersimpan ({scenarios.length})</button>
              </div>
              {entryMode === 'new' ? <>
                <div><h3>Pilih situasi keputusan</h3><p className="sim-editor-subtitle">Pilih situasi yang ingin disimulasikan pada rencana proyek.</p></div>
                <div className="sim-entry-grid">
                  {orderedSituations.map((item, index) => <button type="button" className="sim-entry-card" key={item.situation} disabled={!baseline || busy !== null} onClick={() => void handleCreate(item)}>
                    <span className="sim-entry-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
                    <span className="sim-entry-copy"><strong>{item.label}</strong><span>{item.description}</span></span>
                    <span aria-hidden="true" className="sim-entry-arrow">›</span>
                  </button>)}
                </div>
                {busy === 'create' && <p role="status">Membuat draft skenario...</p>}
              </> : <>
                <label className="field"><span>Cari skenario</span><input type="search" placeholder="Cari nama atau situasi..." value={search} onChange={e => setSearch(e.target.value)} /></label>
                <div className="sim-entry-grid">
                  {filteredScenarios.map(item => <button type="button" className="sim-entry-card" key={item.scenario_id} disabled={busy !== null} onClick={() => handleSelect(item.scenario_id)}>
                    <span className="sim-entry-copy"><strong>{item.name}</strong><span>{situations.find(s => s.situation === item.situation)?.label ?? item.situation} · Snapshot #{item.snapshot_id}</span></span>
                    <span className={`sim-status sim-status-${item.status}`}>{item.status === 'saved' ? 'Tersimpan' : 'Draft'}</span>
                  </button>)}
                </div>
                {!filteredScenarios.length && <p className="sim-editor-subtitle" role="status">{scenarios.length ? 'Tidak ada skenario yang cocok.' : 'Belum ada skenario. Buat skenario baru untuk memulai.'}</p>}
              </>}
            </div>
          </section>) : selected && draft && activeSituation && scenarioBaseline ? (<section className="module-panel sim-config-panel" aria-label="Konfigurasi skenario">
            <div className="sim-config-back"><Button variant="ghost" size="sm" disabled={busy !== null} onClick={startNew}>← Kembali ke pemilihan skenario</Button></div>
            <div className="panel-heading sim-editor-heading">
              <div className="sim-editor-heading-content">
                <h2>
                  {draft.name.trim() || 'Skenario tanpa nama'}
                </h2>
                <p className="sim-editor-subtitle">
                  {activeSituation.label}
                  {dirty && ' · Perubahan belum disimpan'}
                </p>
                <p className="sim-editor-subtitle">{activeSituation.description}</p>
              </div>
              <span className={`sim-status sim-status-${dirty ? 'draft' : selected.status}`}>
                {!dirty && selected.status === 'saved'
                ? 'Tersimpan'
                : 'Draft'}
              </span>
            </div>
            {selected.latest_snapshot_id !== null && selected.latest_snapshot_id !== selected.snapshot_id && (<div className="sim-outdated-notice" role="status">
                <p>
                  Skenario ini memakai baseline lama ({snapshotLabel(selected.snapshot_id, scenarioBaseline.as_of)}).
                  {' '}Baseline terbaru adalah snapshot #{selected.latest_snapshot_id}. Pindahkan untuk
                  memeriksa ulang parameternya terhadap data terbaru; skenario ini beserta hasilnya tetap ada.
                </p>
                <Button type="button" variant="outline" size="sm" disabled={busy !== null} loading={busy === 'rebase'} onClick={() => void handleRebase()}>
                  Pindahkan ke baseline terbaru
                </Button>
              </div>)}
            <form className="sim-editor" noValidate onSubmit={(e) => {
                e.preventDefault();
                void handleSave();
            }}>
              <ScenarioForm baseline={scenarioBaseline} situation={activeSituation} draft={draft} errors={errors} disabled={busy !== null} onChange={handleDraftChange}/>
              <div className="sim-actions">
                <div className="sim-actions-secondary">
                  <Button type="button" variant="outline" disabled={busy !== null} loading={busy === 'duplicate'} onClick={() => void handleDuplicate()}>
                    Duplikat
                  </Button>
                  <Button type="button" variant="danger" className="sim-delete-outline" disabled={busy !== null} loading={busy === 'delete'} onClick={() => setConfirmation({ kind: 'delete' })}>
                    Hapus
                  </Button>
                </div>
                <div className="sim-actions-primary">
                  <Button type="button" variant="ghost" disabled={busy !== null || !workspaceRun} loading={busy === 'result'} onClick={() => void handleViewLastResult()}>
                    Lihat Hasil Terakhir
                  </Button>
                  <Button type="submit" variant="outline" disabled={busy !== null} loading={busy === 'save'}>
                    {busy === 'save' ? 'Menyimpan...' : 'Simpan Skenario'}
                  </Button>
                  <Button type="button" variant="primary" disabled={busy !== null || previewLoading} loading={busy === 'run'} onClick={() => void handleOpenRunDialog()}>
                    Jalankan Simulasi
                  </Button>
                </div>
              </div>
            </form>
          </section>) : (<section className="module-panel">
            <div className="empty-state">
              <p>Memuat konfigurasi skenario...</p>
            </div>
          </section>))}
        {analysisMode && workspaceRun && !expanded && <aside className="module-panel sim-run-summary"><div className="panel-heading"><h2>Skenario aktif</h2></div><div className="sim-run-summary-body"><strong>{activeName}</strong><span className="sr-muted">{situations.find(item => item.situation === workspaceRun.scenario.situation)?.label ?? workspaceRun.scenario.situation}</span><dl>{Object.entries(workspaceRun.parameters).filter(([,value]) => value !== null && value !== undefined).map(([key,value]) => <div key={key}><dt>{getFieldLabel(key)}</dt><dd>{formatRunValue(value, scenarioBaseline?.snapshot_id === workspaceRun.snapshot_id ? scenarioBaseline : null, key)}</dd></div>)}</dl><Button variant="outline" disabled={busy !== null} onClick={() => { setEditing(true); setExpanded(false); }}>Edit konfigurasi</Button><Button variant="primary" disabled={!selected || !draft || busy !== null || previewLoading} onClick={() => void handleOpenRunDialog()}>Jalankan ulang</Button><Button variant="ghost" disabled={busy !== null} onClick={startNew}>Ganti skenario</Button></div></aside>}
        {(workspaceRun || workspaceError) && <section className="sim-workspace-result" aria-label="Hasil simulasi">
          <div className="sr-heading"><h2>Hasil Simulasi</h2>{workspaceRun && <Button variant="outline" size="sm" onClick={() => { if (editing) { setEditing(false); setExpanded(false); } else setExpanded(v => !v); }}>{editing ? 'Lihat hasil' : expanded ? 'Tampilkan ringkasan' : 'Perluas hasil'}</Button>}</div>
          {workspaceError ? <p role="alert">{workspaceError}</p> : !workspaceRun ? <div className="sim-result-empty" role="status"><strong>Belum ada hasil simulasi</strong><p>Konfigurasikan skenario dan jalankan simulasi untuk melihat dampaknya.</p></div> : <>
            <div className="sim-result-context">{(!analysisMode || expanded) && <h3>{activeName}</h3>}{analysisMode && expanded && <div className="sim-result-actions"><Button variant="outline" onClick={() => { setEditing(true); setExpanded(false); }}>Edit konfigurasi</Button><Button variant="primary" size="sm" disabled={!selected || !draft || busy !== null || previewLoading} onClick={() => void handleOpenRunDialog()}>Jalankan ulang</Button></div>}</div>
            <p className="sr-muted">Snapshot #{workspaceRun.snapshot_id} · {workspaceRun.start_date} – {workspaceRun.end_date} · {workspaceRun.saved ? 'Tersimpan' : 'Sementara (tidak tersimpan)'} · {workspaceRun.duration_ms} ms · {workspaceRun.replication ? `Monte Carlo (${workspaceRun.replication.runs} replikasi, seed ${workspaceRun.replication.seed})` : 'Single Simulation'}</p>
            {(workspaceRun.is_stale || resultChanged || (dirty && workspaceRun.saved)) && <p role="status" className="notice notice-warning">Konfigurasi mungkin berbeda dari hasil ini. Jalankan ulang untuk memperbarui hasil.</p>}
            <SimulationResultView run={workspaceRun} workspace workloadRequest={workloadRequest} />
          </>}
        </section>}
      </div>
      <SimulationRunDialog open={runDialogOpen} preview={runPreview} scenarioName={draft?.name || selected?.name || ''} dirty={dirty} loading={previewLoading} running={busy === 'run'} error={runError} onClose={() => { if (busy !== 'run')
        setRunDialogOpen(false); }} onRun={(input) => void handleRunSimulation(input)}/>
    <ConfirmDialog open={confirmation !== null} title={confirmation?.kind === 'delete' ? 'Hapus skenario?' : 'Tinggalkan perubahan?'} description={confirmation?.kind === 'delete'
            ? `Skenario "${selected?.name ?? ''}" akan dihapus permanen.`
            : 'Perubahan lokal yang belum disimpan akan hilang.'} confirmLabel={confirmation?.kind === 'delete' ? 'Hapus' : 'Lanjutkan'} cancelLabel="Batal" destructive loading={busy === 'delete'} onClose={() => { if (!busy)
        setConfirmation(null); }} onConfirm={() => {
            if (busy)
                return;
            if (confirmation?.kind === 'delete') {
                void handleDelete();
            }
            else if (confirmation?.kind === 'leave') {
                const action = confirmation.action;
                setConfirmation(null);
                action();
            }
        }}/>
    </div>);
}
