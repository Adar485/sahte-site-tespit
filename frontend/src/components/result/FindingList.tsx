import { AlertOctagon, AlertTriangle, Info, CircleAlert } from 'lucide-react';
import { SEVERITY_LABELS } from '../../lib/labels';
import type { Finding, FindingSeverity } from '../../types/analysis';

const SEVERITY_STYLES: Record<FindingSeverity, { icon: typeof Info; className: string }> = {
  high: { icon: AlertOctagon, className: 'border border-rose-400/25 bg-rose-500/15 text-rose-300' },
  medium: { icon: AlertTriangle, className: 'border border-amber-400/25 bg-amber-500/15 text-amber-300' },
  low: { icon: CircleAlert, className: 'border border-white/15 bg-white/[0.08] text-white/80' },
  info: { icon: Info, className: 'border border-sky-400/25 bg-sky-500/15 text-sky-300' },
};

export const SEVERITY_RANK: Record<FindingSeverity, number> = { high: 3, medium: 2, low: 1, info: 0 };

export function FindingItem({ finding, context }: { finding: Finding; context?: string }) {
  const style = SEVERITY_STYLES[finding.severity];
  const Icon = style.icon;
  return (
    <li className="flex gap-3.5 py-4 first:pt-0 last:pb-0">
      <span className={`inline-flex size-8 shrink-0 items-center justify-center rounded-lg ${style.className}`}>
        <Icon aria-hidden className="size-[17px]" strokeWidth={2.25} />
      </span>
      <div className="min-w-0">
        <p className="text-[12px] font-bold uppercase tracking-[0.08em] text-white/50">
          {SEVERITY_LABELS[finding.severity]}
          {context && <span className="font-semibold normal-case tracking-normal"> · {context}</span>}
        </p>
        <h4 className="mt-0.5 text-[15px] font-bold text-white">{finding.title}</h4>
        {/* Bitişik harfler kapalı: "xn--" tek bir tire gibi görünmemeli. */}
        <p className="mt-1 text-[15px] leading-6 text-white/75 break-words [font-variant-ligatures:none]">{finding.description}</p>
      </div>
    </li>
  );
}

export function FindingList({ findings, emptyText }: { findings: Finding[]; emptyText?: string }) {
  if (findings.length === 0) {
    return <p className="text-[15px] text-white/55">{emptyText ?? 'Bu bölümde dikkat çeken bir bulgu yok.'}</p>;
  }
  const sorted = [...findings].sort((a, b) => SEVERITY_RANK[b.severity] - SEVERITY_RANK[a.severity]);
  return (
    <ul className="divide-y divide-white/10">
      {sorted.map((finding) => (
        <FindingItem key={finding.id} finding={finding} />
      ))}
    </ul>
  );
}
