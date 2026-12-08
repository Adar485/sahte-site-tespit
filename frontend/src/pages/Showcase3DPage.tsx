import { ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, Globe, Rotate3d, ShieldCheck } from 'lucide-react';
import { type FormEvent, useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { SceneCanvas } from '../showcase3d/SceneCanvas';
import { SHOWCASE_SLIDES } from '../showcase3d/slidesData';

export function Showcase3DPage() {
  useDocumentTitle('3D Vitrin');
  const navigate = useNavigate();

  const [slideIndex, setSlideIndex] = useState(0);
  const [selectedModes, setSelectedModes] = useState<Record<string, number>>({
    url: 0,
    visual: 0,
    syntax: 0,
    engine: 0,
  });
  const [quickUrl, setQuickUrl] = useState('');

  const slide = SHOWCASE_SLIDES[slideIndex];
  const modeIdx = selectedModes[slide.id] ?? 0;
  const currentMode = slide.modes[modeIdx] ?? slide.modes[0];

  const goPrev = useCallback(() => {
    setSlideIndex((prev) => (prev - 1 + SHOWCASE_SLIDES.length) % SHOWCASE_SLIDES.length);
  }, []);

  const goNext = useCallback(() => {
    setSlideIndex((prev) => (prev + 1) % SHOWCASE_SLIDES.length);
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA')) return;
      if (event.key === 'ArrowLeft') goPrev();
      if (event.key === 'ArrowRight') goNext();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [goPrev, goNext]);

  const openAnalyzer = (urlValue?: string) => {
    const trimmed = (urlValue ?? '').trim();
    if (trimmed) {
      navigate(`/?url=${encodeURIComponent(trimmed)}`);
      return;
    }
    navigate('/');
  };

  const handleQuickSubmit = (event: FormEvent) => {
    event.preventDefault();
    openAnalyzer(quickUrl);
  };

  return (
    <div className="relative flex min-h-dvh w-full flex-col overflow-x-hidden bg-[#040812] text-white selection:bg-teal-bright/30 selection:text-white lg:h-dvh lg:overflow-hidden">
      {/* Atmospheric dynamic background */}
      <div
        className="pointer-events-none fixed inset-0 transition-all duration-700 lg:absolute"
        style={{ background: slide.bgGradient }}
        aria-hidden
      />

      {/* Ambient radial color auras */}
      <div
        className="pointer-events-none fixed left-1/2 top-1/2 size-[620px] -translate-x-1/2 -translate-y-1/2 rounded-full opacity-25 blur-[130px] transition-colors duration-700 lg:absolute"
        style={{ background: currentMode.accentHex }}
        aria-hidden
      />
      <div
        className="pointer-events-none fixed -right-24 top-1/4 size-[420px] rounded-full opacity-15 blur-[120px] transition-colors duration-700 lg:absolute"
        style={{ background: currentMode.secondaryHex }}
        aria-hidden
      />

      {/* Giant background editorial watermark typography (like LUXELIVING) */}
      <div
        className="pointer-events-none fixed inset-0 flex items-center justify-center overflow-hidden select-none lg:absolute"
        aria-hidden
      >
        <span
          key={slide.watermark}
          className="text-center font-black uppercase leading-none tracking-[-0.04em] text-white/[0.045] transition-all duration-700"
          style={{ fontSize: 'clamp(5.2rem, 19.5vw, 18rem)' }}
        >
          {slide.watermark}
        </span>
      </div>

      {/* Full-viewport interactive 360° 3D WebGL Canvas */}
      <div className="fixed inset-0 z-10 lg:absolute">
        <SceneCanvas slideId={slide.id} mode={currentMode} />
      </div>

      {/* Studio HUD Overlay — pointer-events-none so the center 3D scene stays draggable 360° */}
      <div className="pointer-events-none relative z-20 flex flex-1 flex-col justify-between px-5 py-5 sm:px-8 sm:py-6 lg:px-12 lg:py-8">
        {/* Top Studio Navbar */}
        <header className="pointer-events-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-xl border border-white/15 bg-white/[0.06] backdrop-blur-md">
              <ShieldCheck className="size-5" style={{ color: currentMode.accentHex }} />
            </div>
            <div className="flex flex-col">
              <span className="text-[13px] font-extrabold tracking-[0.22em] text-white uppercase">
                Sahte Site Avcıları
              </span>
              <span className="text-[10px] font-semibold tracking-[0.18em] text-white/50 uppercase">
                3D Güvenlik Vitrini
              </span>
            </div>
          </div>

          {/* Center Module Navigation Links */}
          <nav aria-label="3D Modül Gezinme" className="hidden items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] p-1 backdrop-blur-xl md:flex">
            {SHOWCASE_SLIDES.map((item, idx) => {
              const active = idx === slideIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSlideIndex(idx)}
                  className={[
                    'rounded-full px-4 py-1.5 text-[13px] font-semibold transition-all duration-300 cursor-pointer',
                    active ? 'bg-white text-[#08101f] shadow-sm' : 'text-white/70 hover:text-white',
                  ].join(' ')}
                >
                  {item.navLabel}
                </button>
              );
            })}
          </nav>

          {/* Primary Top-Right CTA to switch back to the existing Analyzer UI */}
          <button
            type="button"
            onClick={() => openAnalyzer()}
            className="group inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-2 text-[13px] font-bold tracking-wide text-white backdrop-blur-xl transition-all duration-300 hover:border-white/40 hover:bg-white hover:text-[#08101f] cursor-pointer sm:px-5 sm:py-2.5"
          >
            <span>URL Analizine Geç</span>
            <ArrowUpRight className="size-4 transition-transform duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </button>
        </header>

        {/* Middle Hero HUD (Left Info + Specs / Right Mode Switcher) */}
        <div className="my-auto flex flex-col justify-between gap-6 py-6 lg:flex-row lg:items-center lg:py-0">
          {/* Left Editorial & Glass Specs Card */}
          <section className="pointer-events-auto max-w-[360px] space-y-5 lg:max-w-[375px]">
            <div>
              <p
                className="text-[11px] font-bold tracking-[0.24em] uppercase transition-colors duration-500"
                style={{ color: currentMode.accentHex }}
              >
                {slide.eyebrow}
              </p>
              <h1 className="mt-2 text-4xl font-extrabold leading-[1.02] tracking-tight text-white sm:text-5xl lg:text-[54px]">
                <span className="block">{slide.titleTop}</span>
                <span className="block text-white/85">{slide.titleBottom}</span>
              </h1>
              <p className="mt-3 max-w-sm text-[14px] leading-relaxed text-white/65 sm:text-[15px]">
                {slide.description}
              </p>
            </div>

            {/* Frosted Glass Spec Table (LUXELIVING style) */}
            <div className="rounded-2xl border border-white/12 bg-white/[0.05] p-4 backdrop-blur-xl shadow-[0_20px_50px_-20px_rgba(0,0,0,0.75)] sm:p-5">
              <dl className="divide-y divide-white/10 text-[13px]">
                {slide.specs.map((spec) => (
                  <div key={spec.label} className="flex items-center justify-between gap-4 py-2.5 first:pt-0 last:pb-0">
                    <dt className="text-white/50">{spec.label}</dt>
                    <dd className="text-right font-semibold text-white/95">{spec.value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Quick URL Launch & Transition Button to Existing Analyzer */}
            <form
              onSubmit={handleQuickSubmit}
              className="flex flex-col gap-2 rounded-2xl border border-white/12 bg-black/35 p-2 backdrop-blur-xl sm:flex-row sm:items-center"
            >
              <div className="flex flex-1 items-center gap-2.5 px-2.5">
                <Globe className="size-4 shrink-0 text-white/45" />
                <input
                  type="text"
                  value={quickUrl}
                  onChange={(e) => setQuickUrl(e.target.value)}
                  placeholder="Kontrol edilecek URL (opsiyonel)..."
                  aria-label="Kontrol edilecek web adresi"
                  className="w-full bg-transparent py-1.5 text-[13px] text-white placeholder:text-white/40 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-[13px] font-bold text-[#07101f] transition-all duration-300 hover:brightness-110 cursor-pointer"
                style={{ backgroundColor: currentMode.accentHex }}
              >
                <span>{quickUrl.trim() ? 'Adresi Analiz Et' : 'Analiz Ekranına Git'}</span>
                <ArrowRight className="size-4" />
              </button>
            </form>
          </section>

          {/* Right Mode / Material Selector Panel */}
          <aside className="pointer-events-auto flex flex-col items-start gap-3 lg:items-end">
            <div className="text-left lg:text-right">
              <p className="text-[11px] font-bold tracking-[0.22em] text-white/50 uppercase">
                {slide.modeHeading}
              </p>
              <p className="mt-1 text-[12px] font-medium text-white/80">{currentMode.finishLabel}</p>
            </div>

            <div className="flex flex-wrap gap-2 lg:justify-end">
              {slide.modes.map((m, idx) => {
                const isSelected = idx === modeIdx;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setSelectedModes((prev) => ({ ...prev, [slide.id]: idx }))}
                    className={[
                      'rounded-full border px-4 py-2 text-[12px] font-semibold backdrop-blur-xl transition-all duration-300 cursor-pointer',
                      isSelected
                        ? 'border-white/60 bg-white text-[#07101f] shadow-[0_0_24px_rgba(255,255,255,0.22)]'
                        : 'border-white/15 bg-white/[0.06] text-white/80 hover:border-white/35 hover:bg-white/12 hover:text-white',
                    ].join(' ')}
                  >
                    {m.label}
                  </button>
                );
              })}
            </div>

            <div className="mt-1 inline-flex items-center gap-2 rounded-full border border-white/10 bg-black/30 px-3.5 py-1.5 text-[11px] font-medium text-white/65 backdrop-blur-md">
              <Rotate3d className="size-3.5" style={{ color: currentMode.accentHex }} />
              <span>360° Sürükle & İncele</span>
            </div>
          </aside>
        </div>

        {/* Bottom Studio Pagination Bar */}
        <footer className="pointer-events-auto flex items-center justify-between gap-4">
          <span className="hidden font-mono text-[12px] tracking-widest text-white/45 sm:inline">
            {slide.indexLabel} / 0{SHOWCASE_SLIDES.length}
          </span>

          <div className="mx-auto flex items-center gap-3 rounded-full border border-white/10 bg-black/35 px-3 py-1.5 backdrop-blur-xl">
            <button
              type="button"
              onClick={goPrev}
              aria-label="Önceki 3D modül"
              className="flex size-7 items-center justify-center rounded-full text-white/70 transition hover:bg-white/10 hover:text-white cursor-pointer"
            >
              <ChevronLeft className="size-4" />
            </button>

            <div className="flex items-center gap-2" role="tablist" aria-label="3D modül seçimi">
              {SHOWCASE_SLIDES.map((item, idx) => {
                const active = idx === slideIndex;
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    aria-label={item.navLabel}
                    onClick={() => setSlideIndex(idx)}
                    className="h-2 rounded-full transition-all duration-300 cursor-pointer"
                    style={{
                      width: active ? '28px' : '8px',
                      backgroundColor: active ? currentMode.accentHex : 'rgba(255,255,255,0.28)',
                    }}
                  />
                );
              })}
            </div>

            <button
              type="button"
              onClick={goNext}
              aria-label="Sonraki 3D modül"
              className="flex size-7 items-center justify-center rounded-full text-white/70 transition hover:bg-white/10 hover:text-white cursor-pointer"
            >
              <ChevronRight className="size-4" />
            </button>
          </div>

          <span className="hidden text-[11px] font-medium tracking-wider text-white/40 uppercase sm:inline">
            Klavye ← →
          </span>
        </footer>
      </div>
    </div>
  );
}
