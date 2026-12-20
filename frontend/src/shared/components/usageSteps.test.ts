import { describe, expect, it } from 'vitest';
import { dataViews } from '../../modules/data/views';
import { allowed, PERM, type Permission } from '../auth/permissions';
import { USAGE_STEPS } from './usageSteps';

const stepsFor = (...permissions: Permission[]) => allowed(USAGE_STEPS, { permissions }).map((step) => step.key);

// Izin per peran mengikuti ROLES di backend/app/modules/auth/permissions.py.
const KAUR: Permission[] = [PERM.masterDataRead, PERM.baselineRead, PERM.workloadReadAll, PERM.workloadReadOwn, PERM.changeEventWrite, PERM.availabilityWrite];
const ROLES: Record<string, Permission[]> = {
  kaur: KAUR,
  analyst: [...KAUR, PERM.dataQualityRead, PERM.eventLogExport],
  developer: [PERM.masterDataRead, PERM.workloadReadOwn, PERM.changeEventWriteOwn],
  adminData: [PERM.masterDataRead, PERM.masterDataWrite, PERM.importRun, PERM.dataQualityRead, PERM.eventLogExport],
  adminIt: [PERM.userManage],
};

describe('langkah pemakaian per peran (DIG-215)', () => {
  it('setiap peran hanya melihat langkah yang sesuai izinnya', () => {
    expect(stepsFor(...ROLES.kaur)).toEqual(['timeline', 'dependency', 'resource', 'perubahan', 'ketersediaan']);
    expect(stepsFor(...ROLES.analyst)).toEqual(['timeline', 'dependency', 'resource', 'perubahan', 'ketersediaan', 'kualitas']);
    expect(stepsFor(...ROLES.developer)).toEqual(['task-saya']);
    expect(stepsFor(...ROLES.adminData)).toEqual(['master', 'impor', 'alias', 'kualitas']);
    expect(stepsFor(...ROLES.adminIt)).toEqual([]);
  });

  it('langkah ke tab Data selalu menuju tab yang boleh dibuka peran itu', () => {
    for (const permissions of Object.values(ROLES)) {
      const open = allowed(dataViews, { permissions }).map((view) => `/data/${view.key}`);
      const targets = allowed(USAGE_STEPS, { permissions }).map((step) => step.to).filter((to) => to.startsWith('/data/'));
      expect(open).toEqual(expect.arrayContaining(targets));
    }
  });
});
