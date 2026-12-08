import { History, Info, Rotate3d, ScanSearch, TriangleAlert } from 'lucide-react';
import { lazy, Suspense, useEffect, useRef } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { isDemoMode } from '../services';
import { ErrorBoundary } from './ErrorBoundary';
import { StatePanel } from './StatePanel';
import { ButtonLink, Panel } from './ui';

const AnalysisBackdrop3D = lazy(() =>
  import('./analysis3d/AnalysisBackdrop3D').then((mod) => ({ default: mod.AnalysisBackdrop3D })),
);

/** Beklenmeyen bir hata tüm sayfayı boş bırakmak yerine bu mesajı gösterir. */
function PageCrashFallback() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 sm:px-6">
      <Panel className="p-6 sm:p-8">
        <StatePanel
          alert
          headingLevel="h1"
          tone="warning"
          icon={TriangleAlert}
          title="Bu sayfa görüntülenemedi"
          actions={
            <>
              <ButtonLink to="/" icon={ScanSearch}>
                Analiz sayfasına git
              </ButtonLink>
              <ButtonLink to="/gecmis" variant="secondary" icon={History}>
                Geçmişi aç
              </ButtonLink>
            </>
          }
        >
          <p>Beklenmeyen bir sorun oluştu. Başka bir sayfaya geçebilir ya da sayfayı yenileyebilirsiniz.</p>
        </StatePanel>
      </Panel>
    </div>
  );
}

function LogoMark() {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className="size-8 shrink-0 sm:size-9">
      <rect width="32" height="32" rx="9" fill="#0F1E3D" />
      <circle cx="14" cy="14" r="6.5" fill="none" stroke="#19B3A2" strokeWidth="3" />
      <path d="M19 19l6 6" stroke="#19B3A2" strokeWidth="3" strokeLinecap="round" />
      <circle cx="14" cy="14" r="1.8" fill="#F0A21A" />
    </svg>
  );
}

const NAV_ITEMS = [
  { to: '/', label: 'Analiz', icon: ScanSearch, end: true },
  { to: '/gecmis', label: 'Geçmiş', icon: History, end: false },
];

function DemoNotice() {
  return (
    <div className="relative z-20 border-b border-sky-400/20 bg-sky-500/10 text-sky-100 backdrop-blur-md">
      <p className="mx-auto flex max-w-6xl items-start gap-2 px-4 py-2 text-[13px] leading-5 sm:items-center sm:px-6">
        <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-sky-300 sm:mt-0" />
        <span>
          <strong className="font-bold text-white">Demo modu:</strong> Arka uca bağlanılmıyor. Gösterilen sonuçlar ve geçmiş örnek
          verilerden üretilir ve yalnızca bu tarayıcıda saklanır.
        </span>
      </p>
    </div>
  );
}

export function Layout() {
  const location = useLocation();
  const mainRef = useRef<HTMLElement>(null);
  const firstRender = useRef(true);

  // Sayfa değiştiğinde odağı ana içeriğe taşı ve en üste kaydır (ekran okuyucular için).
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    window.scrollTo({ top: 0 });
    mainRef.current?.focus({ preventScroll: true });
  }, [location.pathname]);

  return (
    <div className="relative flex min-h-dvh flex-col overflow-x-hidden bg-[#0a1933] text-white">
      {/* Brighter luminous studio atmospheric background */}
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 z-0"
        style={{ background: 'radial-gradient(circle at 52% 20%, #19457e 0%, #0e274f 48%, #08152c 100%)' }}
      />
      <div
        aria-hidden
        className="pointer-events-none fixed left-1/3 top-1/4 z-0 size-[580px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-teal-bright/25 blur-[140px]"
      />
      <div
        aria-hidden
        className="pointer-events-none fixed right-0 bottom-0 z-0 size-[500px] rounded-full bg-sky-400/20 blur-[130px]"
      />

      <Suspense fallback={null}>
        <AnalysisBackdrop3D />
      </Suspense>

      <a
        href="#icerik"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-teal-bright focus:px-4 focus:py-3 focus:font-bold focus:text-[#04101c]"
      >
        İçeriğe geç
      </a>

      {isDemoMode && <DemoNotice />}

      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#050b16]/70 backdrop-blur-2xl">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" className="flex min-h-11 min-w-0 items-center gap-2.5 rounded-lg pr-2 sm:gap-3">
            <LogoMark />
            <span className="text-[15px] font-extrabold tracking-[0.06em] whitespace-nowrap text-white uppercase sm:text-[16px]">
              Sahte Site Avcıları
            </span>
          </Link>

          <nav aria-label="Ana gezinme">
            <ul className="flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] p-1">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={end}
                    className={({ isActive }) =>
                      [
                        'relative inline-flex min-h-9 items-center gap-2 rounded-full px-3.5 text-[14px] font-semibold transition-all duration-200',
                        isActive ? 'bg-white text-[#07101f] shadow-sm' : 'text-white/75 hover:bg-white/10 hover:text-white',
                      ].join(' ')
                    }
                  >
                    <Icon aria-hidden className="hidden size-[16px] sm:block" strokeWidth={2.25} />
                    <span>{label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>

      <main id="icerik" ref={mainRef} tabIndex={-1} className="relative z-10 flex-1 outline-none">
        <ErrorBoundary resetKey={location.pathname} fallback={<PageCrashFallback />}>
          <Outlet />
        </ErrorBoundary>
      </main>

      <footer className="relative z-10 border-t border-white/10 bg-[#040812]/60 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-6 text-[13px] text-white/50 sm:flex-row sm:justify-between sm:px-6">
          <p>Sahte Site Avcıları · Phishing risk değerlendirmesi</p>
          <p>Sonuçlar bir değerlendirmedir; hiçbir sonuç güvenlik garantisi değildir.</p>
        </div>
      </footer>

      <Link
        to="/3d"
        aria-label="3D arayüz vitrinini aç"
        className="fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 rounded-full border border-white/20 bg-[#091326]/85 px-4 py-2.5 text-[13px] font-bold text-white backdrop-blur-xl shadow-[0_14px_34px_-10px_rgba(0,0,0,0.8)] transition-all duration-200 hover:-translate-y-0.5 hover:border-teal-bright/50 hover:bg-[#0e1e38]"
      >
        <Rotate3d aria-hidden className="size-4 text-teal-bright" />
        <span>3D Arayüz</span>
      </Link>
    </div>
  );
}
