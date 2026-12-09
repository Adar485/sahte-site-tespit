import { CircleDashed, Lightbulb, ShieldAlert } from 'lucide-react';
import { lazy, Suspense } from 'react';
import { DEFAULT_RECOMMENDATIONS, MODULE_ORDER, RISK_LABELS } from '../../lib/labels';
import type { AnalysisResult, RiskAssessment, RiskLevel } from '../../types/analysis';
import { RiskTag, TONE_STYLES } from '../risk';
import { Eyebrow } from '../ui';

const RiskCore3DCanvas = lazy(() =>
  import('../analysis3d/AnalysisStage3DCanvas').then((mod) => ({ default: mod.RiskCore3DCanvas })),
);

const BANDS: Array<{ level: RiskLevel; label: string; from: number; to: number }> = [
  { level: 'low', label: 'Düşük', from: 0, to: 39 },
  { level: 'suspicious', label: 'Şüpheli', from: 40, to: 69 },
  { level: 'high', label: 'Yüksek', from: 70, to: 100 },
];

function RiskScale({ risk }: { risk: RiskAssessment }) {
  const score = risk.score;
  const bands = risk.threshold != null ? [
    { level: 'low' as const, label: 'Düşük', from: 0, to: risk.threshold * 100 },
    { level: 'high' as const, label: 'Yüksek', from: risk.threshold * 100, to: 100 },
  ] : BANDS;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[13px] font-bold text-white/75">Risk puanı</p>
        <p className="tabular-nums text-white">
          {score === null ? (
            <span className="text-[15px] font-semibold text-white/50">Puan yok</span>
          ) : (
            <>
              <span className="text-3xl font-extrabold tracking-tight">{score}</span>
              <span className="text-[15px] font-semibold text-white/50"> / 100</span>
            </>
          )}
        </p>
      </div>
      <div className="relative mt-3" role="img" aria-label={
          score === null
            ? `Risk düzeyi: ${RISK_LABELS[risk.level]}. Sayısal puan yok.`
            : `Risk puanı 100 üzerinden ${score}; ${RISK_LABELS[risk.level]} aralığında.`
        }>
        <div className="flex gap-1">
          {bands.map((band) => {
            const active = band.level === risk.level;
            return (
              <div key={band.level} className="flex-1" style={{ flexGrow: band.to - band.from + 1 }}>
                <div className={`h-2.5 rounded-full ${active ? TONE_STYLES[band.level].bright : 'bg-white/12'}`} />
                <p className={`mt-1.5 text-[12px] font-semibold ${active ? TONE_STYLES[band.level].text : 'text-white/45'}`}>{band.label}</p>
              </div>
            );
          })}
        </div>
        {score !== null && (
          <span
            aria-hidden
            className="absolute -top-1 h-[18px] w-1.5 -translate-x-1/2 rounded-full border-2 border-[#081222] bg-white shadow-[0_0_10px_rgba(255,255,255,0.8)]"
            style={{ left: `${score}%` }}
          />
        )}
      </div>
      <p className="mt-3 text-[13px] leading-5 text-white/55">
        {risk.threshold != null
          ? `XGBoost model skoru gösterilir. Yüksek risk eşiği ${(risk.threshold * 100).toFixed(1)} / 100. Bu skor doğrulanmış bir olasılık veya güvenlik garantisi değildir.`
          : 'Risk puanı tüm bölümlerin bulgularını birleştirir. Benzerlik puanlarından ayrıdır ve bir olasılık değildir.'}
      </p>
    </div>
  );
}

export function partialNote(result: AnalysisResult): string | null {
  if (result.status !== 'partial') return null;
  const completed = MODULE_ORDER.filter((key) => result.modules[key].status === 'completed');
  if (completed.length === 1 && completed[0] === 'url') return 'Yalnızca URL incelenebildi';
  return `${MODULE_ORDER.length} bölümden ${completed.length} tanesi incelenebildi`;
}

export function RiskVerdict({ result, risk }: { result: AnalysisResult; risk: RiskAssessment }) {
  const style = TONE_STYLES[risk.level];
  const wafBlocked = result.modelVersion === 'WAF-Bot-Korumasi';
  const highRisk = risk.level === 'high' || result.modelVersion === 'Kural-On-Filtre';
  const Icon = wafBlocked ? ShieldAlert : style.icon;
  const partial = partialNote(result);

  return (
    <section
      aria-labelledby="genel-sonuc"
      className={`overflow-hidden rounded-2xl border bg-white/[0.045] backdrop-blur-2xl shadow-[0_28px_70px_-24px_rgba(0,0,0,0.85)] ${wafBlocked ? 'border-sky-400/35' : style.border}`}
    >
      <div className={`h-1.5 ${wafBlocked ? 'bg-linear-to-r from-sky-400 via-amber-300 to-sky-400' : style.bright}`} aria-hidden />
      <div className="grid gap-8 p-6 sm:p-8 lg:grid-cols-[1fr_330px] lg:gap-10">
        <div>
          <Eyebrow>Genel değerlendirme</Eyebrow>
          <div className="mt-3 flex items-start gap-4">
            <span className={`inline-flex size-14 shrink-0 items-center justify-center rounded-2xl ${
              wafBlocked ? 'border border-sky-400/30 bg-sky-500/15 text-amber-200' : `${style.soft} ${style.text}`
            }`}>
              <Icon aria-hidden className="size-8" strokeWidth={2} />
            </span>
            <div className="min-w-0">
              <h1 id="genel-sonuc" className={`text-[28px] font-extrabold leading-tight tracking-[-0.02em] sm:text-4xl ${
                wafBlocked ? 'text-amber-200' : style.text
              }`}>
                {wafBlocked
                  ? 'Güvenlik Duvarı Geçilemedi (Bot Koruması)'
                  : highRisk ? 'Sahte Site (Yüksek Risk)' : RISK_LABELS[risk.level]}
              </h1>
              {wafBlocked && (
                <span className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-sky-400/35 bg-sky-500/15 px-2 py-1 text-[13px] font-semibold text-sky-200">
                  <ShieldAlert aria-hidden className="size-4" />
                  WAF / CAPTCHA
                </span>
              )}
              {highRisk && <RiskTag tone="high" className="mt-2" />}
              {partial && (
                <p className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-white/15 bg-white/[0.06] px-2.5 py-1 text-[13px] font-semibold text-white/80">
                  <CircleDashed aria-hidden className="size-4" />
                  Kısmi analiz: {partial}
                </p>
              )}
            </div>
          </div>
          {risk.summary && <p className="mt-5 max-w-2xl text-[17px] leading-7 text-white/90">{risk.summary}</p>}

          <div className="mt-5 flex max-w-2xl gap-3 rounded-xl border border-white/10 bg-black/30 p-4">
            <Lightbulb aria-hidden className="mt-0.5 size-5 shrink-0 text-teal-bright" />
            <div>
              <p className="text-[14px] font-bold text-white">Ne yapmalısınız?</p>
              <p className="mt-0.5 text-[15px] leading-6 text-white/75">
                {risk.recommendation ?? DEFAULT_RECOMMENDATIONS[risk.level]}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col justify-between gap-4 border-t border-white/10 pt-6 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-1">
          <div className="overflow-hidden rounded-xl border border-white/10 bg-black/30">
            <Suspense fallback={<div className="h-44" />}>
              <RiskCore3DCanvas level={risk.level} />
            </Suspense>
          </div>
          <RiskScale risk={risk} />
        </div>
      </div>
    </section>
  );
}
