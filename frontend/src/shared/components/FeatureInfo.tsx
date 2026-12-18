/** Penjelasan satu fitur: fungsi selalu terlihat, rincian dibuka bila perlu (DIG-240). */
export type FeatureInfoText = {
  /** Satu kalimat: untuk apa tab ini. */
  purpose: string;
  /** Tabel atau berkas asal datanya. */
  source: string;
  /** Cara membaca atau memakai isinya. */
  howTo: string;
  /** Fitur lain yang memakai data ini, atau hubungannya dengan fitur lain. */
  relation: string;
};

const ROWS: { key: Exclude<keyof FeatureInfoText, 'purpose'>; label: string }[] = [
  { key: 'source', label: 'Sumber data' },
  { key: 'howTo', label: 'Cara membaca' },
  { key: 'relation', label: 'Hubungan dengan fitur lain' },
];

export function FeatureInfo({ info }: { info: FeatureInfoText }) {
  return (
    <details className="feature-info">
      <summary><span>{info.purpose}</span> <span className="feature-info-more">Penjelasan</span></summary>
      <dl>
        {ROWS.map(({ key, label }) => <div key={key}><dt>{label}</dt><dd>{info[key]}</dd></div>)}
      </dl>
    </details>
  );
}
