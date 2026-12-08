import { Check, Circle, Loader2, Minus, X } from 'lucide-react';
import { STAGE_DESCRIPTIONS, STAGE_LABELS, STAGE_ORDER } from '../lib/labels';
import type { AnalysisStage } from '../types/analysis';

export type StageState = 'pending' | 'active' | 'done' | 'failed' | 'skipped';

const STATE_TEXT: Record<StageState, string> = {
  pending: 'Sırada',
  active: 'Sürüyor',
  done: 'Tamamlandı',
  failed: 'Tamamlanamadı',
  skipped: 'Atlandı',
};

/** Mevcut aşamaya ve (varsa) hataya göre her aşamanın durumunu hesaplar. */
export function stageStates(options: { current?: AnalysisStage; failedAt?: AnalysisStage; allDone?: boolean }): Record<AnalysisStage, StageState> {
  const states = {} as Record<AnalysisStage, StageState>;
  const pivot = options.failedAt ?? options.current;
  const pivotIndex = pivot ? STAGE_ORDER.indexOf(pivot) : -1;

  STAGE_ORDER.forEach((stage, index) => {
    if (options.allDone) states[stage] = 'done';
    else if (index < pivotIndex) states[stage] = 'done';
    else if (index === pivotIndex) states[stage] = options.failedAt ? 'failed' : 'active';
    else states[stage] = options.failedAt ? 'skipped' : 'pending';
  });
  return states;
}

function StageIcon({ state }: { state: StageState }) {
  const base = 'relative z-10 inline-flex size-9 shrink-0 items-center justify-center rounded-full border transition-all duration-300';
  switch (state) {
    case 'done':
      return (
        <span className={`${base} border-emerald-400 bg-emerald-500 text-white shadow-[0_0_20px_rgba(35,162,106,0.75)]`}>
          <Check aria-hidden className="size-4.5" strokeWidth={3} />
        </span>
      );
    case 'active':
      return (
        <span className={`${base} border-teal-bright bg-teal-bright/20 text-teal-bright shadow-[0_0_24px_rgb(25_179_162/0.55)]`}>
          <span aria-hidden className="absolute inset-0 rounded-full border border-teal-bright/60 motion-safe:animate-ping" />
          <Loader2 aria-hidden className="size-4 motion-safe:animate-spin" strokeWidth={2.75} />
        </span>
      );
    case 'failed':
      return (
        <span className={`${base} border-rose-400 bg-rose-500 text-white shadow-[0_0_16px_rgb(238_99_82/0.5)]`}>
          <X aria-hidden className="size-4" strokeWidth={3} />
        </span>
      );
    case 'skipped':
      return (
        <span className={`${base} border-white/15 bg-white/[0.06] text-white/40`}>
          <Minus aria-hidden className="size-4" strokeWidth={2.75} />
        </span>
      );
    default:
      return (
        <span className={`${base} border-white/15 bg-white/[0.03] text-white/25`}>
          <Circle aria-hidden className="size-2.5 fill-current" />
        </span>
      );
  }
}

export function StageList({ states, compact = false }: { states: Record<AnalysisStage, StageState>; compact?: boolean }) {
  return (
    <ol className="relative space-y-2.5">
      {STAGE_ORDER.map((stage, index) => {
        const state = states[stage];
        const isLast = index === STAGE_ORDER.length - 1;
        const rowTone =
          state === 'active'
            ? 'border-teal-bright/70 bg-white/[0.16] shadow-[0_14px_34px_-16px_rgb(25_179_162/0.55)]'
            : state === 'done'
              ? 'border-emerald-400/55 bg-emerald-500/[0.14]'
              : state === 'failed'
                ? 'border-rose-400/45 bg-rose-500/12'
                : 'border-white/18 bg-white/[0.07]';

        return (
          <li
            key={stage}
            className={`relative flex items-start gap-3.5 rounded-xl border transition-all duration-300 ${compact ? 'p-3' : 'p-3.5 sm:p-4'} ${rowTone}`}
          >
            {!isLast && (
              <span
                aria-hidden
                className={`absolute left-[31px] sm:left-[33px] top-12 -bottom-3 w-0.5 overflow-hidden rounded-full ${
                  state === 'done' ? 'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.75)]' : 'bg-white/20'
                }`}
              >
                {state === 'active' && (
                  <span className="block h-1/2 w-full bg-linear-to-b from-transparent via-teal-bright to-transparent motion-safe:animate-flow" />
                )}
              </span>
            )}
            <StageIcon state={state} />
            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="flex flex-wrap items-baseline gap-x-2 text-[15px] font-bold">
                  <span className="font-mono text-[12px] text-white/50">0{index + 1}</span>
                  <span className={state === 'pending' || state === 'skipped' ? 'text-white/60' : 'text-white'}>
                    {STAGE_LABELS[stage]}
                  </span>
                </p>
                <span
                  className={[
                    'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold tracking-wide uppercase',
                    state === 'active'
                      ? 'bg-teal-bright/20 text-teal-bright'
                      : state === 'done'
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : state === 'failed'
                          ? 'bg-rose-500/20 text-rose-300'
                          : 'bg-white/[0.08] text-white/55',
                  ].join(' ')}
                >
                  {state === 'done' && <Check aria-hidden className="size-3" strokeWidth={3} />}
                  {STATE_TEXT[state]}
                </span>
              </div>
              {!compact && (state === 'active' || state === 'failed') && (
                <p className="mt-1.5 text-[13px] leading-5 text-white/65">{STAGE_DESCRIPTIONS[stage]}</p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
