import { Loader2, type LucideIcon } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Link, type LinkProps } from 'react-router-dom';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';
type Size = 'md' | 'lg';

const VARIANTS: Record<Variant, string> = {
  primary:
    'bg-teal-bright text-[#05101d] font-bold hover:bg-[#27cbb9] active:bg-[#19b3a2] disabled:bg-white/15 disabled:text-white/45 shadow-[0_10px_28px_-8px_rgb(25_179_162/0.55)]',
  secondary:
    'bg-white/[0.07] text-white border border-white/15 backdrop-blur-xl hover:border-white/30 hover:bg-white/[0.12] disabled:text-white/40',
  ghost: 'text-white/75 hover:bg-white/[0.08] hover:text-white disabled:text-white/35',
  danger: 'bg-coral-bright text-white hover:bg-coral disabled:opacity-60 shadow-[0_10px_24px_-8px_rgb(238_99_82/0.5)]',
};

const SIZES: Record<Size, string> = {
  md: 'min-h-11 px-4 text-[15px] gap-2 rounded-xl',
  lg: 'min-h-14 px-6 text-base gap-2.5 rounded-xl',
};

export function buttonClasses(variant: Variant = 'primary', size: Size = 'md', extra = '') {
  return [
    'inline-flex items-center justify-center font-semibold transition-all duration-200 select-none cursor-pointer',
    'disabled:cursor-not-allowed',
    VARIANTS[variant],
    SIZES[size],
    extra,
  ].join(' ');
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  icon?: LucideIcon;
  loading?: boolean;
}

export function Button({ variant, size, icon: Icon, loading, children, className = '', disabled, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={buttonClasses(variant, size, className)}
    >
      {loading ? (
        <Loader2 aria-hidden className="size-[1.1em] motion-safe:animate-spin" />
      ) : (
        Icon && <Icon aria-hidden className="size-[1.1em]" strokeWidth={2.25} />
      )}
      {children}
    </button>
  );
}

interface ButtonLinkProps extends LinkProps {
  variant?: Variant;
  size?: Size;
  icon?: LucideIcon;
}

export function ButtonLink({ variant, size, icon: Icon, children, className = '', ...rest }: ButtonLinkProps) {
  return (
    <Link {...rest} className={buttonClasses(variant, size, className)}>
      {Icon && <Icon aria-hidden className="size-[1.1em]" strokeWidth={2.25} />}
      {children}
    </Link>
  );
}

/** Bölüm başlıklarının üstündeki küçük etiket. */
export function Eyebrow({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <p className={`text-[11px] font-bold uppercase tracking-[0.2em] ${/\btext-(?!\[)/.test(className) ? '' : 'text-teal-bright'} ${className}`}>
      {children}
    </p>
  );
}

export function Panel({ children, className = '', as: Tag = 'section' }: { children: ReactNode; className?: string; as?: 'section' | 'div' | 'article' }) {
  return (
    <Tag
      className={`rounded-2xl border border-white/18 bg-white/[0.075] backdrop-blur-2xl shadow-[0_24px_60px_-24px_rgba(0,0,0,0.75)] ${className}`}
    >
      {children}
    </Tag>
  );
}

/** Adresleri tek satırda, eşit aralıklı yazı tipiyle gösterir; uzun adresler kırılır. */
export function UrlText({ url, className = '' }: { url: string; className?: string }) {
  return <span className={`font-mono text-[0.92em] break-all ${className}`}>{url}</span>;
}
