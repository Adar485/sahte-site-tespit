import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

interface StatePanelProps {
  icon: LucideIcon;
  title: string;
  children?: ReactNode;
  actions?: ReactNode;
  tone?: 'neutral' | 'warning' | 'danger';
  /** Hata mesajları için role="alert" kullanılır. */
  alert?: boolean;
  headingLevel?: 'h1' | 'h2' | 'h3';
  className?: string;
}

const TONES = {
  neutral: 'bg-white/[0.08] border border-white/12 text-white/80',
  warning: 'bg-amber-500/15 border border-amber-400/25 text-amber-300',
  danger: 'bg-rose-500/15 border border-rose-400/25 text-rose-300',
};

/** Boş durumlar, hata ve uyarı mesajları için ortak gövde. */
export function StatePanel({
  icon: Icon,
  title,
  children,
  actions,
  tone = 'neutral',
  alert,
  headingLevel: Heading = 'h2',
  className = '',
}: StatePanelProps) {
  return (
    <div role={alert ? 'alert' : undefined} className={`flex flex-col items-start gap-4 sm:flex-row sm:gap-5 ${className}`}>
      <span className={`inline-flex size-12 shrink-0 items-center justify-center rounded-xl ${TONES[tone]}`}>
        <Icon aria-hidden className="size-6" strokeWidth={2} />
      </span>
      <div className="min-w-0 flex-1">
        <Heading className="text-lg font-bold text-white">{title}</Heading>
        {children && <div className="mt-1.5 max-w-prose text-[15px] leading-6 text-white/75">{children}</div>}
        {actions && <div className="mt-4 flex flex-wrap gap-2.5">{actions}</div>}
      </div>
    </div>
  );
}
