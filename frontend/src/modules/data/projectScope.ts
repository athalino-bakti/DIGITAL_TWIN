import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';

/** Nama parameter URL untuk proyek yang sedang dikelola di modul Data. */
export const PROJECT_PARAM = 'proyek';

/**
 * Tab Data yang isinya bisa dipersempit ke satu proyek. Tab lain (anggota, peran, libur, dst.)
 * berlaku lintas proyek, jadi pilihan proyek tidak mengubah isinya.
 */
export const PROJECT_SCOPED_VIEWS: ReadonlySet<string> = new Set(['task', 'perubahan', 'impor', 'kompleksitas', 'konflik']);

/** Tautan ke tab lain dengan tetap membawa proyek yang sedang dipilih. */
export function withProject(path: string, projectId: string): string {
  return projectId ? `${path}?${PROJECT_PARAM}=${encodeURIComponent(projectId)}` : path;
}

/**
 * Proyek yang sedang dipilih di modul Data, disimpan di URL (?proyek=) supaya tetap sama
 * saat berpindah tab, bisa dibagikan, dan bertahan saat halaman dimuat ulang.
 */
export function useProjectScope(): [string, (projectId: string) => void] {
  const [params, setParams] = useSearchParams();
  const projectId = params.get(PROJECT_PARAM) ?? '';
  const setProjectId = useCallback((next: string) => {
    setParams((current) => {
      const copy = new URLSearchParams(current);
      if (next) copy.set(PROJECT_PARAM, next);
      else copy.delete(PROJECT_PARAM);
      return copy;
    }, { replace: true });
  }, [setParams]);
  return [projectId, setProjectId];
}
