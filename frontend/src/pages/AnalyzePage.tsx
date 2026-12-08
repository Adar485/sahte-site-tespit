import { RotateCcw, ServerOff } from 'lucide-react';
import { useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { DemoScenarioList } from '../components/DemoScenarioList';
import { StatePanel } from '../components/StatePanel';
import { Button, Eyebrow } from '../components/ui';
import { UrlForm, type UrlFormHandle } from '../components/UrlForm';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useStartAnalysis } from '../hooks/useStartAnalysis';
import { STAGE_DESCRIPTIONS } from '../lib/labels';
import { isDemoMode } from '../services';

const CHECKS = [
  { title: 'Adres', text: 'Alan adının yazımı, başka adlara benzerliği ve yönlendirmeler.' },
  { title: 'Görünüm', text: 'Sayfanın ekran görüntüsü, bilinen sayfalarla karşılaştırılır.' },
  { title: 'Metin', text: 'Parola, ödeme ya da acele işlem isteyen ifadeler.' },
  { title: 'HTML yapısı', text: 'Formların verileri nereye gönderdiği, gizli öğeler ve betikler.' },
];

export function AnalyzePage() {
  useDocumentTitle();
  const [params] = useSearchParams();
  const formRef = useRef<UrlFormHandle>(null);
  const { start, pending, error, reset } = useStartAnalysis();
  const [lastUrl, setLastUrl] = useState<string | null>(null);

  const submit = (url: string) => {
    setLastUrl(url);
    start(url);
  };

  return (
    <div className="mx-auto max-w-6xl px-4 pb-20 pt-10 sm:px-6 sm:pt-14 lg:pt-16">
      <div className="max-w-3xl">
        <Eyebrow className="text-teal-bright">Phishing risk değerlendirmesi</Eyebrow>
        <h1 className="mt-3 text-[34px] font-extrabold leading-[1.08] tracking-[-0.025em] text-white sm:text-5xl lg:text-[54px]">
          Şüphelendiğiniz bağlantıyı açmadan önce kontrol edin.
        </h1>
        <p className="mt-4 max-w-2xl text-[17px] leading-7 text-white/70">
          Web adresini girin; adresi, sayfanın görünümünü, metnini ve HTML yapısını inceleyip phishing riskine dair bir
          değerlendirme hazırlayalım.
        </p>
      </div>

      <div className="mt-8 max-w-3xl rounded-2xl border border-white/20 bg-white/[0.08] p-5 backdrop-blur-2xl shadow-[0_28px_70px_-24px_rgba(0,0,0,0.75)] sm:mt-10 sm:p-7">
        <UrlForm
          ref={formRef}
          initialValue={params.get('url') ?? ''}
          submitting={pending}
          onSubmit={submit}
          onChange={() => error && reset()}
        />

        {pending && (
          <p role="status" className="sr-only">
            Analiz başlatılıyor, lütfen bekleyin.
          </p>
        )}

        {error && !pending && (
          <div className="mt-2 border-t border-white/10 pt-5">
            <StatePanel
              alert
              icon={ServerOff}
              tone="warning"
              title={error.code === 'service_unavailable' ? 'Analiz servisine ulaşılamıyor' : 'Analiz başlatılamadı'}
              actions={
                <>
                  {/* Sunucu adresi reddettiyse aynı isteği tekrarlamak anlamsızdır; adres düzeltilmelidir. */}
                  {error.code !== 'bad_request' && (
                    <Button icon={RotateCcw} variant="secondary" onClick={() => lastUrl && start(lastUrl)} disabled={!lastUrl}>
                      Yeniden dene
                    </Button>
                  )}
                  {isDemoMode && (
                    <Button
                      variant="ghost"
                      onClick={() => {
                        reset();
                        document.getElementById('demo-adresleri')?.scrollIntoView({ block: 'center' });
                        (document.querySelector('#demo-adresleri ~ ul button') as HTMLButtonElement | null)?.focus({
                          preventScroll: true,
                        });
                      }}
                    >
                      Örnek adresleri göster
                    </Button>
                  )}
                </>
              }
            >
              <p>{error.message}</p>
              {error.code === 'bad_request' && <p className="mt-1">Adresi düzeltip yeniden gönderin.</p>}
            </StatePanel>
          </div>
        )}
      </div>

      <div className="mt-14 grid grid-cols-[minmax(0,1fr)] gap-10 lg:mt-18 lg:grid-cols-[1.1fr_1fr] lg:gap-12">
        <section aria-labelledby="neler-inceleniyor">
          <Eyebrow>Nasıl çalışır</Eyebrow>
          <h2 id="neler-inceleniyor" className="mt-1 text-2xl font-bold tracking-tight text-white">
            Dört açıdan inceleme
          </h2>
          <p className="mt-2 max-w-xl text-[15px] leading-6 text-white/65">
            Her bölüm kendi bulgularını üretir; genel değerlendirme bu bulguların birlikte yorumlanmasıyla hazırlanır. Belirli
            bir marka listesine bağlı değildir.
          </p>
          <ol className="mt-6 grid gap-3.5 sm:grid-cols-2">
            {CHECKS.map((check, index) => (
              <li
                key={check.title}
                className="group rounded-2xl border border-white/12 bg-white/[0.045] p-5 backdrop-blur-xl transition-all duration-300 hover:-translate-y-0.5 hover:border-teal-bright/40 hover:bg-white/[0.07]"
              >
                <span className="inline-flex rounded-md border border-teal-bright/30 bg-teal-bright/10 px-2 py-0.5 font-mono text-[12px] font-bold text-teal-bright">
                  0{index + 1}
                </span>
                <h3 className="mt-3 text-[16px] font-bold text-white">{check.title}</h3>
                <p className="mt-1 text-[14px] leading-6 text-white/60">{check.text}</p>
              </li>
            ))}
          </ol>
          <p className="mt-5 max-w-xl text-[14px] leading-6 text-white/50">
            {STAGE_DESCRIPTIONS.page_fetch} Sonuçlar bir değerlendirmedir: düşük risk, sitenin güvenli olduğunu garanti etmez.
          </p>
        </section>

        {isDemoMode && <DemoScenarioList onPick={(url) => formRef.current?.fill(url)} />}
      </div>
    </div>
  );
}
