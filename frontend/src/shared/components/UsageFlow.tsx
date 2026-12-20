import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../auth/AuthProvider';
import { allowed } from '../auth/permissions';
import { USAGE_STEPS } from './usageSteps';

const STORAGE_KEY = 'jc.usage-flow.closed';

function wasClosed(): boolean {
  try { return localStorage.getItem(STORAGE_KEY) === 'true'; }
  catch { return false; }
}

/** Alur penggunaan sesuai izin akun. Terbuka saat pertama kali, lalu mengikuti pilihan terakhir pengguna (DIG-215). */
export function UsageFlow() {
  const { user } = useAuth();
  const [open, setOpen] = useState(() => !wasClosed());
  const steps = allowed(USAGE_STEPS, user);
  if (steps.length === 0) return null;

  const onToggle = (next: boolean) => {
    setOpen(next);
    try { localStorage.setItem(STORAGE_KEY, String(!next)); }
    catch { /* Penyimpanan browser bisa tidak tersedia. */ }
  };

  return (
    <details className="feature-info usage-flow" open={open} onToggle={(event) => onToggle(event.currentTarget.open)}>
      <summary>Alur penggunaan sesuai peran kamu</summary>
      <ol className="usage-steps">
        {steps.map((step) => (
          <li key={step.key}>
            <NavLink to={step.to} className="usage-step-link">{step.label}</NavLink>
            <p>{step.hint}</p>
          </li>
        ))}
      </ol>
    </details>
  );
}
