import { AlertCircle, ArrowRight, Globe, X } from 'lucide-react';
import { forwardRef, useId, useImperativeHandle, useRef, useState, type FormEvent } from 'react';
import { normalizeUrl, validationMessage } from '../lib/url';
import { isDemoMode } from '../services';
import { Button } from './ui';

export interface UrlFormHandle {
  fill(value: string): void;
  focus(): void;
}

interface UrlFormProps {
  initialValue?: string;
  submitting: boolean;
  onSubmit(url: string): void;
  onChange?(): void;
}

export const UrlForm = forwardRef<UrlFormHandle, UrlFormProps>(function UrlForm(
  { initialValue = '', submitting, onSubmit, onChange },
  ref,
) {
  const [value, setValue] = useState(initialValue);
  const [touched, setTouched] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const helpId = useId();
  const messageId = useId();

  useImperativeHandle(ref, () => ({
    fill(next) {
      setValue(next);
      setTouched(false);
      onChange?.();
      inputRef.current?.focus();
    },
    focus() {
      inputRef.current?.focus();
    },
  }));

  const result = normalizeUrl(value);
  const showError = touched && !result.ok;
  const showNormalized = result.ok && result.wasNormalized;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!result.ok) {
      inputRef.current?.focus();
      return;
    }
    // Canlı modda yazılan adres gönderilir; tek normalleştirme arka uçtadır.
    onSubmit(isDemoMode ? result.url : value.trim());
  }

  const frameState = submitting
    ? 'border-white/15 bg-white/[0.04]'
    : showError
      ? 'border-rose-400/70 bg-black/45 focus-within:shadow-[0_0_0_4px_rgb(238_99_82/0.2)]'
      : 'border-white/20 bg-black/40 focus-within:border-teal-bright focus-within:shadow-[0_0_0_4px_rgb(25_179_162/0.2)]';

  return (
    <form onSubmit={handleSubmit} noValidate aria-busy={submitting}>
      <label htmlFor={inputId} className="mb-2.5 block text-[14px] font-bold tracking-wide text-white/85">
        İncelenecek web adresi
      </label>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch">
        <div className={`group relative flex flex-1 items-center rounded-xl border transition-[border-color,box-shadow] ${frameState}`}>
          <Globe
            aria-hidden
            className={`pointer-events-none absolute left-4 size-5 ${showError ? 'text-rose-400' : 'text-white/45 group-focus-within:text-teal-bright'}`}
          />
          <input
            ref={inputRef}
            id={inputId}
            type="url"
            inputMode="url"
            autoComplete="url"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            enterKeyHint="go"
            placeholder="ornek.com/giris"
            value={value}
            disabled={submitting}
            aria-invalid={showError || undefined}
            aria-describedby={`${helpId} ${messageId}`}
            onChange={(event) => {
              setValue(event.target.value);
              onChange?.();
            }}
            className="h-15 w-full min-w-0 rounded-xl bg-transparent pl-12 pr-12 font-mono text-[16px] text-white outline-none placeholder:font-sans placeholder:text-white/35 focus-visible:outline-none disabled:cursor-not-allowed disabled:text-white/45 sm:text-lg"
          />
          {value && !submitting && (
            <button
              type="button"
              onClick={() => {
                setValue('');
                setTouched(false);
                onChange?.();
                inputRef.current?.focus();
              }}
              className="absolute right-2 inline-flex size-11 cursor-pointer items-center justify-center rounded-lg text-white/55 hover:bg-white/10 hover:text-white"
            >
              <X aria-hidden className="size-5" />
              <span className="sr-only">Adresi temizle</span>
            </button>
          )}
        </div>

        <Button type="submit" size="lg" loading={submitting} className="h-15 text-[16px] sm:min-w-44">
          {submitting ? 'Başlatılıyor…' : 'Analiz et'}
          {!submitting && <ArrowRight aria-hidden className="size-5" strokeWidth={2.25} />}
        </Button>
      </div>

      <p id={helpId} className="mt-3 text-[13px] leading-6 text-white/55">
        E-postada, mesajda ya da reklamda gördüğünüz bağlantıyı yapıştırın. Başına <span className="font-mono text-white/80">https://</span>{' '}
        yazmanız gerekmez.
      </p>

      <div id={messageId} aria-live="polite" className="min-h-8">
        {showError && !result.ok && (
          <p className="mt-2 flex items-start gap-2 text-[14px] font-semibold leading-6 text-rose-300">
            <AlertCircle aria-hidden className="mt-1 size-4 shrink-0" />
            {validationMessage(result)}
          </p>
        )}
        {showNormalized && result.ok && !submitting && (
          <p className="mt-2 text-[14px] leading-6 text-white/70">
            Adres <span className="font-mono font-semibold break-all text-teal-bright">{result.url}</span> olarak incelenecek.
          </p>
        )}
      </div>
    </form>
  );
});
