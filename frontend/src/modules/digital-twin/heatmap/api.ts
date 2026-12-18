import { apiGet } from '../../../shared/api/client';
import type { AbsenceType } from '../../data/availability/api';

/** Respons GET /digital-twin/workload-heatmap (DIG-188). Versi formula RLI di `formula_version`. */
export type HeatmapWeek = {
  week_start: string;
  week_end: string;
  working_days: number;
  holidays: string[];
};

export type HeatmapCategory = {
  code: string;
  label: string;
  min: number | null;
  max: number | null;
  overload: boolean;
};

export type HeatmapSummary = {
  week_start: string;
  overloaded: number;
  resources: number;
};

export type HeatmapCell = {
  week_start: string;
  rli: number | null;
  category: string;
  project_load: number;
  non_project_load: number;
  capacity: number;
  available_days: number;
  onboarding_factor: number;
  tasks: number;
  workload_items: number;
};

export type HeatmapRow = {
  resource_id: string;
  resource_name: string;
  primary_role_id: string;
  capacity_reference: number;
  is_onboarding: boolean;
  cells: HeatmapCell[];
};

export type WorkloadHeatmap = {
  as_of: string;
  formula_version: string;
  provisional: boolean;
  weeks: HeatmapWeek[];
  categories: HeatmapCategory[];
  summary: HeatmapSummary;
  rows: HeatmapRow[];
};

export type HeatmapParams = {
  weeks?: number;
  role_id?: string;
  project_id?: string;
  resource_id?: string;
};

export function getWorkloadHeatmap(params: HeatmapParams, signal?: AbortSignal) {
  const search = new URLSearchParams();
  if (params.weeks) search.set('weeks', String(params.weeks));
  if (params.role_id) search.set('role_id', params.role_id);
  if (params.project_id) search.set('project_id', params.project_id);
  if (params.resource_id) search.set('resource_id', params.resource_id);
  const text = search.toString();
  return apiGet<WorkloadHeatmap>(`/digital-twin/workload-heatmap${text ? `?${text}` : ''}`, signal);
}

/** Respons GET /digital-twin/workload-heatmap/{resource_id}/{week_start} (DIG-237). */
export type HeatmapCellDetail = {
  resource_id: string;
  resource_name: string;
  capacity_reference: number;
  working_days: number;
  cell: HeatmapCell;
  mandays_total: number;
  tasks: { task_id: string; task_name: string; project_name: string; complexity_id: string; complexity_name: string; load_weight: number; estimated_days: number; active_days: number; contribution: number; mandays: number }[];
  items: { item_id: string; item_type: string; severity: string | null; is_hotfix: boolean; weight: number; active_days: number; contribution: number }[];
  absences: { absence_type: AbsenceType; date_start: string; date_end: string; working_days: number }[];
  holidays: { holiday_date: string; holiday_name: string }[];
};

export const getHeatmapCellDetail = (resourceId: string, weekStart: string, signal?: AbortSignal) => apiGet<HeatmapCellDetail>(`/digital-twin/workload-heatmap/${resourceId}/${weekStart}`, signal);
