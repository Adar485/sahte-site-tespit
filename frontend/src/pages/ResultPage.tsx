import { ArrowLeft, ArrowRight, Check, FileX, History, Hourglass, Loader2, RotateCcw, ScanSearch, ServerOff } from 'lucide-react';
import { useParams } from 'react-router-dom';
import { AnalysisProgress } from '../components/AnalysisProgress';
import { FailedVerdict } from '../components/result/FailedVerdict';
import { KeyFindings } from '../components/result/KeyFindings';
import { ModuleTabs } from '../components/result/ModuleTabs';
import { CaptureSection } from '../components/result/CaptureSection';
import { ResultMeta } from '../components/result/ResultMeta';
import { RiskVerdict } from '../components/result/RiskVerdict';
import { UnscoredVerdict } from '../components/result/UnscoredVerdict';
import { StatePanel } from '../components/StatePanel';
import { Button, ButtonLink, Panel } from '../components/ui';
import { useAnalysisJob } from '../hooks/useAnalysisJob';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useStartAnalysis } from '../hooks/useStartAnalysis';
import { FAILED_LABEL, RISK_LABELS } from '../lib/labels';
import { hostnameOf } from '../lib/url';
import type { AnalysisResult } from '../types/analysis';

export function ResultPage() {
  const { id = '' } = useParams();
  const { view, retry } = useAnalysisJob(id);

  const title =
    view.phase === 'done'
      ? `${view.result.risk ? RISK_LABELS[view.result.risk.level] : view.result.status === 'failed' ? FAILED_LABEL : 'URL incelemesi'} · ${hostnameOf(view.result.submittedUrl)}`
      : view.phase === 'error'
        ? 'Sonuç açılamadı'
        : 'Analiz sürüyor';
  useDocumentTitle(title);

  switch (view.phase) {
    case 'loading':
      return (
        <div className="mx-auto flex max-w-2xl items-center gap-3 px-4 py-20 text-white/75 sm:px-6" role="status">
          <Loader2 aria-hidden className="size-5 text-teal-bright motion-safe:animate-spin" />
          Sonuç yükleniyor…
        </div>
      );
    case 'running':
      return <AnalysisProgress submittedUrl={view.submittedUrl} stage={view.stage} />;
    case 'finishing':
      return <AnalysisProgress submittedUrl={view.result.submittedUrl} completed />;
    case 'error':
      return (
        <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6 sm:py-20">
          <Panel className="p-6 sm:p-8">
            {view.error.code === 'not_found' ? (
              <StatePanel
                headingLevel="h1"
                icon={FileX}
                title="Sonuç bulunamadı"
                actions={
                  <>
                    <ButtonLink to="/" icon={ScanSearch}>
                      Yeni analiz başlat
                    </ButtonLink>
                    <ButtonLink to="/gecmis" variant="secondary" icon={History}>
                      Geçmişe dön
                    </ButtonLink>
                  </>
                }
              >
                <p>{view.error.message}</p>
              </StatePanel>
            ) : (
              <StatePanel
                alert
                headingLevel="h1"
                tone="warning"
                icon={view.error.code === 'client_timeout' ? Hourglass : ServerOff}
                title={
                  view.error.code === 'client_timeout'
                    ? 'Sonuç henüz hazır değil'
                    : view.error.code === 'request_timeout'
                      ? 'Sunucu zamanında yanıt vermedi'
                      : 'Analiz servisine ulaşılamıyor'
                }
                actions={
                  <>
                    <Button icon={RotateCcw} onClick={retry}>
                      {view.error.code === 'client_timeout' ? 'Yeniden kontrol et' : 'Yeniden dene'}
                    </Button>
                    <ButtonLink to="/" variant="secondary" icon={ArrowLeft}>
                      Ana sayfaya dön
                    </ButtonLink>
                  </>
                }
              >
                <p>{view.error.message}</p>
              </StatePanel>
            )}
          </Panel>
        </div>
      );
    case 'done':
      // key: başka bir analize geçildiğinde sekme vb. iç durum sıfırlanır.
      return <ResultView key={view.result.id} result={view.result} />;
  }
}

function ResultView({ result }: { result: AnalysisResult }) {
  const restart = useStartAnalysis();
  const anyModuleCompleted = Object.values(result.modules).some((module) => module.status === 'completed');

  const rerunButton = (variant: 'primary' | 'secondary') => (
    <Button variant={variant} icon={RotateCcw} loading={restart.pending} onClick={() => restart.start(result.submittedUrl)}>
      {result.status === 'failed' ? 'Yeniden dene' : 'Yeniden analiz et'}
    </Button>
  );

  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 pt-6 sm:px-6 sm:pt-8">
      <nav aria-label="Sonuç işlemleri" className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <ButtonLink to="/" variant="ghost" icon={ArrowLeft} className="-ml-3">
          Yeni analiz
        </ButtonLink>
        <div className="flex flex-wrap gap-2">
          {result.status !== 'failed' && rerunButton('secondary')}
          <ButtonLink to="/gecmis" variant="secondary" icon={History}>
            Geçmiş
          </ButtonLink>
        </div>
      </nav>

      {restart.error && (
        <div className="mb-6 rounded-2xl border border-amber-400/30 bg-amber-500/10 p-5 backdrop-blur-xl">
          <StatePanel alert tone="warning" icon={ServerOff} title="Analiz yeniden başlatılamadı" actions={
            <Button variant="secondary" onClick={restart.reset}>Kapat</Button>
          }>
            <p>{restart.error.message}</p>
          </StatePanel>
        </div>
      )}

      <div className="space-y-6">
        {result.status !== 'failed' && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-400/25 bg-emerald-500/[0.08] px-4 py-3 backdrop-blur-xl">
            <span className="inline-flex items-center gap-2 text-[13px] font-bold text-emerald-200">
              <span className="inline-flex size-6 items-center justify-center rounded-full bg-emerald-500 text-white shadow-[0_0_14px_rgba(35,162,106,0.75)]">
                <Check aria-hidden className="size-3.5" strokeWidth={3} />
              </span>
              Analiz Akışı Tamamlandı
            </span>
            <ol className="flex flex-wrap items-center gap-1.5 text-[12px] font-semibold">
              {[
                { label: 'URL', ok: result.modules.url.status === 'completed' },
                { label: 'Sayfa', ok: Boolean(result.capture && result.capture.status !== 'failed') },
                { label: 'İçerik', ok: result.modules.visual.status === 'completed' || result.modules.text.status === 'completed' || result.modules.html.status === 'completed' },
                {
                  label: 'Karar',
                  ok: result.risk !== null
                    || result.modelVersion === 'WAF-Bot-Korumasi'
                    || result.modelVersion === 'Kural-On-Filtre'
                    || result.status === 'completed',
                },
              ].map((step, idx, arr) => (
                <li key={step.label} className="flex items-center gap-1.5">
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 ${
                      step.ok
                        ? 'border-emerald-400/45 bg-emerald-500/20 text-emerald-200'
                        : 'border-white/15 bg-white/[0.05] text-white/55'
                    }`}
                  >
                    {step.ok && <Check aria-hidden className="size-3 text-emerald-300" strokeWidth={3} />}
                    {step.label}
                  </span>
                  {idx < arr.length - 1 && <ArrowRight aria-hidden className="size-3 text-white/30" />}
                </li>
              ))}
            </ol>
          </div>
        )}

        {result.risk ? (
          <RiskVerdict result={result} risk={result.risk} />
        ) : result.status !== 'failed' ? (
          <UnscoredVerdict reason={result.assessmentMessage} capture={result.capture ?? null} visualReady={Boolean(result.modules.visual.data?.embedding)}
            contentModules={[
              ...(result.modules.text.status === 'completed' ? ['Metin'] : []),
              ...(result.modules.html.status === 'completed' ? ['HTML/DOM'] : []),
            ]} />
        ) : (
          <FailedVerdict
            failure={result.failure ?? { code: 'unknown', stage: 'scoring', message: 'Analiz sonucu oluşturulamadı.' }}
            actions={
              <>
                {rerunButton('primary')}
                <ButtonLink to={`/?url=${encodeURIComponent(result.submittedUrl)}`} variant="secondary" icon={ScanSearch}>
                  Adresi düzenle
                </ButtonLink>
              </>
            }
          />
        )}

        <ResultMeta result={result} />

        {result.capture && <CaptureSection capture={result.capture} />}

        {result.risk && <KeyFindings result={result} />}
      </div>

      {anyModuleCompleted && (
        <div className="mt-12">
          <ModuleTabs result={result} />
        </div>
      )}

      {result.isDemo && (
        <p className="mt-10 border-t border-white/10 pt-5 text-[13px] leading-5 text-white/50">
          Bu sonuç örnek veriden üretildi; girilen adres gerçekten incelenmedi.
        </p>
      )}
    </div>
  );
}
