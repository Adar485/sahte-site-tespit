import { CircleSlash, Clock, ScanSearch, Shield, ShieldAlert, ShieldX, type LucideIcon } from 'lucide-react';
import { FAILED_LABEL, RISK_LABELS, RISK_SHORT_LABELS } from '../lib/labels';
import type { HistoryEntry, RiskLevel } from '../types/analysis';

export type Tone = RiskLevel | 'failed' | 'pending' | 'unscored';

interface ToneStyle {
  icon: LucideIcon;
  text: string;
  soft: string;
  bright: string;
  border: string;
}

export const TONE_STYLES: Record<Tone, ToneStyle> = {
  low: {
    icon: Shield,
    text: 'text-emerald-300',
    soft: 'bg-emerald-500/15 border border-emerald-400/25',
    bright: 'bg-emerald-400',
    border: 'border-emerald-400/30',
  },
  suspicious: {
    icon: ShieldAlert,
    text: 'text-amber-300',
    soft: 'bg-amber-500/15 border border-amber-400/25',
    bright: 'bg-amber-400',
    border: 'border-amber-400/30',
  },
  high: {
    icon: ShieldX,
    text: 'text-rose-300',
    soft: 'bg-rose-500/15 border border-rose-400/25',
    bright: 'bg-rose-500',
    border: 'border-rose-400/30',
  },
  failed: {
    icon: CircleSlash,
    text: 'text-slate-300',
    soft: 'bg-white/[0.07] border border-white/15',
    bright: 'bg-slate-400',
    border: 'border-white/15',
  },
  unscored: {
    icon: ScanSearch,
    text: 'text-slate-300',
    soft: 'bg-white/[0.07] border border-white/15',
    bright: 'bg-slate-400',
    border: 'border-white/15',
  },
  pending: {
    icon: Clock,
    text: 'text-sky-300',
    soft: 'bg-sky-500/15 border border-sky-400/25',
    bright: 'bg-sky-400',
    border: 'border-sky-400/30',
  },
};

/**
 * Geçmiş kaydının görsel tonu. Risk düzeyi yalnızca gerçekten varsa kullanılır;
 * eksik risk asla "düşük risk" olarak gösterilmez.
 */
export function toneOf(level: RiskLevel | null, status?: HistoryEntry['status']): Tone {
  if (status === 'pending' || status === 'running') return 'pending';
  if (level) return level;
  return status === 'failed' ? 'failed' : 'unscored';
}

export function toneLabel(tone: Tone, short = false): string {
  if (tone === 'failed') return short ? 'Tamamlanamadı' : FAILED_LABEL;
  if (tone === 'pending') return 'Sürüyor';
  if (tone === 'unscored') return 'Değerlendirilmedi';
  return short ? RISK_SHORT_LABELS[tone] : RISK_LABELS[tone];
}

/** Risk düzeyini simge + metin + renk ile birlikte gösteren küçük etiket. */
export function RiskTag({ tone, className = '' }: { tone: Tone; className?: string }) {
  const style = TONE_STYLES[tone];
  const Icon = style.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[13px] font-semibold whitespace-nowrap ${style.soft} ${style.text} ${className}`}
    >
      <Icon aria-hidden className="size-4" strokeWidth={2.25} />
      {toneLabel(tone, true)}
    </span>
  );
}
