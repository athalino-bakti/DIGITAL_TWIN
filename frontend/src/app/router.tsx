import { createBrowserRouter, Link, Navigate, useLocation } from 'react-router-dom';
import { AppLayout } from './AppLayout';
import { RequireAuth } from './RequireAuth';
import { HomeRedirect, RequirePermission } from './RequirePermission';
import { PERM } from '../shared/auth/permissions';
import { LoginPage } from '../modules/auth/LoginPage';
import { DataPage } from '../modules/data/DataPage';
import { DigitalTwinPage } from '../modules/digital-twin/DigitalTwinPage';
import { SimulasiPage } from '../modules/simulasi/SimulasiPage';
import { EvaluasiPage } from '../modules/evaluasi/EvaluasiPage';
import { DssPage } from '../modules/dss/DssPage';
import { ReportingPage } from '../modules/reporting/ReportingPage';
import { UsersPage } from '../modules/users/UsersPage';

function SimulationWorkspaceRoute() {
  const location = useLocation();
  return <SimulasiPage key={location.key} />;
}

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    // Semua halaman aplikasi wajib login (DIG-87).
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <HomeRedirect /> },
          {
            path: 'data',
            element: <RequirePermission permission={PERM.masterDataRead} />,
            children: [
              { index: true, element: <Navigate to="proyek" replace /> },
              { path: ':view', element: <DataPage /> },
            ],
          },
          {
            path: 'digital-twin',
            element: <RequirePermission permission={PERM.baselineRead} />,
            children: [
              { index: true, element: <Navigate to="timeline" replace /> },
              { path: ':view', element: <DigitalTwinPage /> },
            ],
          },
          {
            element: <RequirePermission permission={PERM.baselineRead} />,
            children: [
              { path: 'simulasi/:scenarioId?', element: <SimulationWorkspaceRoute /> },
              { path: 'simulasi/:scenarioId/result', element: <SimulationWorkspaceRoute /> },
              { path: 'evaluasi', element: <EvaluasiPage /> },
              { path: 'dss', element: <DssPage /> },
              { path: 'laporan', element: <ReportingPage /> },
            ],
          },
          {
            // Kelola akun (DIG-243): hanya Admin IT.
            element: <RequirePermission permission={PERM.userManage} />,
            children: [{ path: 'pengguna', element: <UsersPage /> }],
          },
          { path: '*', element: <section className="empty-state"><h2>Halaman tidak ditemukan</h2><Link to="/">Kembali ke halaman awal</Link></section> },
        ],
      },
    ],
  },
]);
