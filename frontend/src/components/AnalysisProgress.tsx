import { ArrowRight, Check, Rotate3d, X } from 'lucide-react';
import { lazy, Suspense } from 'react';
import { STAGE_LABELS, STAGE_ORDER } from '../lib/labels';
import type { AnalysisStage } from '../types/analysis';
import { StageList, stageStates } from './StageList';
import { ButtonLink, Eyebrow, Panel, UrlText } from './ui';

const AnalysisStage3DCanvas = lazy(() =>
  import('./analysis3d/AnalysisStage3DCanvas').then((mod) => ({ default: mod.AnalysisStage3DCanvas })),
);

interface AnalysisProgressProps {
  submittedUrl: string;
  stage?: AnalysisStage;
  /** Tüm aşamalar tamamlandı, sonuç ekranına geçiliyor. */
  completed?: boolean;
}

export function AnalysisProgress({ submittedUrl, stage, completed }: AnalysisProgressProps) {
  const activeStage: AnalysisStage = stage ?? 'url_check';
  const states = stageStates({ current: activeStage, allDone: completed });
  const stepIndex = completed ? STAGE_ORDER.length : STAGE_ORDER.indexOf(activeStage);
  const percent = Math.max(12, Math.round((stepIndex / STAGE_ORDER.length) * 100));

  const announcement = completed
    ? 'Analiz tamamlandı. Sonuç hazırlanıyor.'
    : `${STAGE_ORDER.length} adımdan ${stepIndex + 1}. adım: ${STAGE_LABELS[activeStage]}.`;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-14">
      <Panel className="overflow-hidden border-white/20 bg-white/[0.11]">
        <div className="relative h-1.5 bg-white/10" aria-hidden>
          <div
            className="absolute inset-y-0 left-0 bg-linear-to-r from-teal-bright via-sky-400 to-teal-bright transition-[width] duration-500 shadow-[0_0_16px_rgb(25_179_162/0.8)]"
            style={{ width: `${completed ? 100 : percent}%` }}
          />
          {!completed && (
            <div className="absolute inset-y-0 left-0 w-1/3 bg-linear-to-r from-transparent via-white/70 to-transparent motion-safe:animate-progress motion-reduce:hidden" />
          )}
        </div>

        <div className="grid gap-8 p-5 sm:p-8 lg:grid-cols-[1.15fr_0.85fr] lg:items-center">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Eyebrow className={completed ? 'text-emerald-300' : 'text-teal-bright'}>
                {completed ? 'Analiz tamamlandı' : 'Analiz sürüyor'}
              </Eyebrow>
              <span className="rounded-full border border-white/15 bg-white/[0.06] px-3 py-0.5 font-mono text-[12px] font-bold text-white/85">
                {completed ? '100%' : `%${Math.round(((stepIndex + 0.5) / STAGE_ORDER.length) * 100)}`}
              </span>
            </div>

            <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-white sm:text-[32px]">
              {completed ? 'Sonuç hazır' : 'Sayfa inceleniyor'}
            </h1>
            <p className="mt-2.5 inline-flex max-w-full items-center rounded-xl border border-white/10 bg-black/35 px-3.5 py-2 text-[14px] text-white/85">
              <span className="sr-only">İncelenen adres: </span>
              <UrlText url={submittedUrl} className="text-teal-bright" />
            </p>

            <div role="status" aria-live="polite" className="sr-only">
              {announcement}
            </div>

            {/* Clear horizontal flow summary strip */}
            <ol aria-label="Analiz akışı özeti" className="mt-5 flex flex-wrap items-center gap-1.5">
              {STAGE_ORDER.map((item, idx) => {
                const s = states[item];
                const isDone = s === 'done';
                const isActive = s === 'active';
                return (
                  <li key={item} className="flex items-center gap-1.5">
                    <span
                      className={[
                        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-bold transition-all',
                        isDone
                          ? 'border-emerald-400/50 bg-emerald-500/20 text-emerald-200'
                          : isActive
                            ? 'border-teal-bright/60 bg-teal-bright/20 text-teal-bright shadow-[0_0_12px_rgb(25_179_162/0.35)]'
                            : 'border-white/12 bg-white/[0.04] text-white/45',
                      ].join(' ')}
                    >
                      {isDone ? (
                        <Check aria-hidden className="size-3.5 text-emerald-300" strokeWidth={3} />
                      ) : (
                        <span className="font-mono">0{idx + 1}</span>
                      )}
                      <span>{STAGE_LABELS[item].split(' ')[0]}</span>
                    </span>
                    {idx < STAGE_ORDER.length - 1 && (
                      <ArrowRight aria-hidden className={`size-3.5 ${isDone ? 'text-emerald-400' : 'text-white/25'}`} />
                    )}
                  </li>
                );
              })}
            </ol>

            <div className="mt-5">
              <StageList states={states} />
            </div>

            <div className="mt-7 flex flex-col-reverse gap-3 border-t border-white/10 pt-5 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-[13px] text-white/55">Bu işlem genellikle birkaç saniye sürer.</p>
              {!completed && (
                <ButtonLink to="/" variant="ghost" icon={X}>
                  Vazgeç
                </ButtonLink>
              )}
            </div>
          </div>

          {/* Live interactive 3D pipeline visualizer */}
          <div className="relative flex flex-col items-center justify-between rounded-2xl border border-white/20 bg-white/[0.07] p-4 backdrop-blur-xl">
            <div className="flex w-full items-center justify-between text-[11px] font-bold tracking-[0.18em] text-white/50 uppercase">
              <span>{STAGE_LABELS[activeStage]}</span>
              <span className="inline-flex items-center gap-1.5 text-teal-bright">
                <Rotate3d className="size-3.5" />
                360° Canlı
              </span>
            </div>

            <div className="w-full flex-1">
              <Suspense
                fallback={
                  <div className="flex h-64 items-center justify-center text-xs font-semibold tracking-widest text-white/40 uppercase">
                    3D Tarayıcı Hazırlanıyor…
                  </div>
                }
              >
                <AnalysisStage3DCanvas stage={activeStage} completed={completed} />
              </Suspense>
            </div>

            <p className="text-center text-[12px] text-white/50">
              {completed ? 'Tüm modüller senkronize edildi.' : '3D tarama çekirdeğini sürükleyerek inceleyebilirsiniz.'}
            </p>
          </div>
        </div>
      </Panel>
    </div>
  );
}
