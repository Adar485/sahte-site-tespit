import { ArrowDown, Flag, ImageOff, Lock, LockOpen, TextSearch } from 'lucide-react';
import { formatNumber } from '../../lib/format';
import { MODULE_LABELS, PHRASE_CATEGORY_LABELS } from '../../lib/labels';
import { displayUrl } from '../../lib/url';
import type {
  HtmlModuleResult,
  KeyPhrase,
  ModuleResult,
  SimilarityMatch,
  TextModuleResult,
  UrlModuleResult,
  VisualModuleResult,
} from '../../types/analysis';
import { StatePanel } from '../StatePanel';
import { UrlText } from '../ui';
import { Block, Facts } from './blocks';
import { FindingList } from './FindingList';
import { SimilarityMeter, SimilarityNote } from './Similarity';
import { UrlInspectionDetails } from './UrlInspectionDetails';

function SimilarityBlock({ title, matches, emptyText }: { title: string; matches: SimilarityMatch[]; emptyText: string }) {
  return (
    <Block title={title}>
      {matches.length > 0 ? (
        <div className="space-y-4">
          {matches.map((match) => (
            <SimilarityMeter key={match.reference} match={match} />
          ))}
          <SimilarityNote />
        </div>
      ) : (
        <p className="text-[15px] text-white/55">{emptyText}</p>
      )}
    </Block>
  );
}

/** Modül hiç çalışmadıysa ya da veri üretemediyse gösterilen bilinçli boş durum. */
export function ModuleUnavailable({ module, assessed = true }: { module: ModuleResult; assessed?: boolean }) {
  const isSkipped = module.status === 'skipped';
  return (
    <StatePanel
      headingLevel="h3"
      icon={module.key === 'visual' ? ImageOff : TextSearch}
      title={isSkipped ? `${MODULE_LABELS[module.key]} çalıştırılmadı` : module.summary}
    >
      <p>{module.unavailableReason ?? 'Bu bölüm için veri alınamadı.'}</p>
      <p className="mt-2 text-[14px] text-white/50">
        {assessed ? 'Genel değerlendirme, yalnızca tamamlanan bölümlerin bulgularıyla yapıldı.' : 'Genel risk değerlendirmesi henüz yapılmadı.'}
      </p>
    </StatePanel>
  );
}

/* ------------------------------------------------------------------ */

export function UrlDetails({ module }: { module: UrlModuleResult }) {
  const data = module.data;
  if (data && 'featureSchemaVersion' in data) return <UrlInspectionDetails findings={module.findings} data={data} />;
  return (
    <div className="space-y-6">
      <Block title="Bulgular">
        <FindingList findings={module.findings} />
      </Block>

      {data && (
        <>
          <Block title="Adres bilgileri">
            <Facts
              items={[
                { label: 'Ana makine', value: <UrlText url={data.hostname} /> },
                { label: 'Kayıtlı alan adı', value: <UrlText url={data.registeredDomain} /> },
                { label: 'Uzantı', value: <span className="font-mono">.{data.topLevelDomain}</span> },
                { label: 'Alt alan adları', value: data.subdomains.length ? <span className="font-mono">{data.subdomains.join(', ')}</span> : 'Yok' },
                {
                  label: 'Bağlantı',
                  value: (
                    <span className="inline-flex items-center gap-1.5">
                      {data.usesHttps ? <Lock aria-hidden className="size-4 text-teal-bright" /> : <LockOpen aria-hidden className="size-4 text-amber-300" />}
                      {data.usesHttps ? 'HTTPS (şifreli)' : 'HTTP (şifresiz)'}
                    </span>
                  ),
                },
                { label: 'Adres uzunluğu', value: `${formatNumber(data.urlLength)} karakter` },
              ]}
            />
          </Block>

          <Block title="Yönlendirme zinciri" aside={<span className="text-[13px] font-semibold text-white/50">{data.redirectChain.length ? `${data.redirectChain.length - 1} yönlendirme` : 'Yönlendirme yok'}</span>}>
            {data.redirectChain.length ? (
              <ol className="space-y-1">
                {data.redirectChain.map((url, index) => (
                  <li key={`${url}-${index}`}>
                    {index > 0 && <ArrowDown aria-hidden className="mb-1 ml-3 size-4 text-white/45" />}
                    <div className="flex items-baseline gap-3 rounded-lg border border-white/12 bg-black/35 px-3 py-2">
                      <span className="shrink-0 text-[12px] font-bold text-white/50">{index === 0 ? 'Başlangıç' : index === data.redirectChain.length - 1 ? 'Son' : `${index}.`}</span>
                      <UrlText url={displayUrl(url)} className="text-[14px] text-white" />
                    </div>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-[15px] text-white/55">Adres doğrudan açıldı; başka bir adrese yönlendirilmedi.</p>
            )}
          </Block>

          <SimilarityBlock
            title="Yazım benzerliği"
            matches={data.lookalikes}
            emptyText="Bu alan adına yazımca belirgin biçimde benzeyen başka bir alan adı bulunmadı."
          />
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */

function Screenshot({ data, pageUrl }: { data: NonNullable<VisualModuleResult['data']>; pageUrl: string | null }) {
  return (
    <figure>
      <div className="overflow-hidden rounded-xl border border-white/15 bg-black/50">
        <div className="flex items-center gap-2 border-b border-white/10 bg-white/[0.05] px-3 py-2" aria-hidden>
          <span className="flex gap-1.5">
            <span className="size-2.5 rounded-full bg-white/25" />
            <span className="size-2.5 rounded-full bg-white/25" />
            <span className="size-2.5 rounded-full bg-white/25" />
          </span>
          {pageUrl && <span className="ml-2 min-w-0 truncate rounded-md bg-black/40 px-2 py-0.5 font-mono text-[12px] text-white/65">{displayUrl(pageUrl)}</span>}
        </div>
        {data.screenshotUrl ? (
          <img src={data.screenshotUrl} alt={data.screenshotAlt} loading="lazy" width={1366} height={768} className="block aspect-[1366/768] w-full bg-white object-cover object-top" />
        ) : (
          <div className="flex aspect-[1366/768] flex-col items-center justify-center gap-2 bg-black/40 p-6 text-center">
            <ImageOff aria-hidden className="size-8 text-white/45" />
            <p className="text-[15px] font-bold text-white">Ekran görüntüsü yok</p>
          </div>
        )}
      </div>
      <figcaption className="mt-2 text-[13px] text-white/50">
        {data.screenshotUrl ? `Güvenli ortamda alınan ekran görüntüsü · ${data.viewport}` : 'Bu analizde ekran görüntüsü alınamadı.'}
      </figcaption>
    </figure>
  );
}

export function VisualDetails({ module, pageUrl, assessed }: { module: VisualModuleResult; pageUrl: string | null; assessed?: boolean }) {
  if (module.status !== 'completed' || !module.data) {
    return (
      <div className="rounded-xl border border-dashed border-white/20 bg-black/25 p-5 sm:p-7">
        <ModuleUnavailable module={module} assessed={assessed} />
      </div>
    );
  }
  const data = module.data;
  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
      <Screenshot data={data} pageUrl={pageUrl} />
      <div className="space-y-6">
        {data.embedding && (
          <Block title="Görsel özellikler">
            <Facts items={[
              { label: 'Model', value: data.embedding.modelId },
              { label: 'Vektör boyutu', value: `${data.embedding.dimensions}` },
              { label: 'Görüntü boyutu', value: `${data.embedding.imageWidth} × ${data.embedding.imageHeight}` },
              { label: 'Normalizasyon', value: data.embedding.normalized ? 'L2' : 'Yok' },
            ]} />
            <p className="mt-3 text-[13px] text-white/50">Görüntü kırpılmadan 224 × 224 alana sığdırılır. Bu özellikler tek başına güvenlik kararı vermez.</p>
          </Block>
        )}
        <SimilarityBlock
          title="En yakın görsel eşleşme"
          matches={data.closestMatch ? [data.closestMatch] : []}
          emptyText={data.reference?.status === 'unavailable'
            ? 'Referans görsel deposu henüz yapılandırılmadı; görsel benzerlik karşılaştırması yapılmadı.'
            : 'Bilinen sayfalarla belirgin bir görsel eşleşme bulunmadı.'}
        />
        <Block title="Bulgular">
          <FindingList findings={module.findings} />
        </Block>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */

const PHRASE_STYLES: Record<KeyPhrase['category'], string> = {
  urgency: 'bg-amber-500/15 text-amber-200 border-amber-400/30',
  credentials: 'bg-rose-500/15 text-rose-200 border-rose-400/30',
  payment: 'bg-rose-500/15 text-rose-200 border-rose-400/30',
  reward: 'bg-amber-500/15 text-amber-200 border-amber-400/30',
  neutral: 'bg-white/[0.06] text-white/80 border-white/15',
};

export function TextDetails({ module, assessed }: { module: TextModuleResult; assessed?: boolean }) {
  if (module.status !== 'completed' || !module.data) return <ModuleUnavailable module={module} assessed={assessed} />;
  const data = module.data;
  return (
    <div className="space-y-6">
      <Block title="Sayfadaki metinden alıntı" aside={<span className="text-[13px] font-semibold text-white/50">{data.language} · {formatNumber(data.wordCount)} kelime</span>}>
        {data.excerpt ? (
          <blockquote className="rounded-r-xl border-l-4 border-teal-bright/60 bg-black/35 py-3 pl-4 pr-3 text-[16px] leading-7 text-white/90">“{data.excerpt}”</blockquote>
        ) : (
          <p className="text-[15px] text-white/55">Sayfada okunabilir metin bulunamadı.</p>
        )}
      </Block>

      <Block title="Dikkat çeken ifadeler">
        {data.keyPhrases.length ? (
          <ul className="flex flex-wrap gap-2">
            {data.keyPhrases.map((item) => (
              <li key={item.phrase} className={`rounded-lg border px-3 py-1.5 ${PHRASE_STYLES[item.category]}`}>
                <span className="block text-[15px] font-semibold">“{item.phrase}”</span>
                <span className="block text-[12px] font-bold opacity-90">{PHRASE_CATEGORY_LABELS[item.category]}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-[15px] text-white/55">Dikkat çeken bir ifade bulunmadı.</p>
        )}
      </Block>

      {data.metrics && (
        <Block title="Metin özellikleri">
          <Facts items={[
            { label: 'Karakter sayısı', value: formatNumber(data.metrics.characterCount) },
            { label: 'Kelime sayısı', value: formatNumber(data.metrics.wordCount) },
            { label: 'Bildirilen dil', value: data.languageSource === 'html_lang' ? `${data.language} (HTML lang)` : 'Sayfa dil bildirmedi' },
            { label: 'Ünlem sayısı', value: formatNumber(data.metrics.exclamationCount) },
          ]} />
        </Block>
      )}
      {data.embedding && (
        <Block title="Anlamsal metin vektörü">
          <Facts items={[
            { label: 'Model', value: data.embedding.modelId },
            { label: 'Boyut', value: `${data.embedding.dimensions}` },
            { label: 'İşlenen parça', value: `${data.embedding.chunkCount}` },
            { label: 'İşlenen token', value: `${data.embedding.processedTokenCount}` },
          ]} />
          {data.embedding.truncated && <p className="mt-3 text-[14px] text-white/50">Uzun metnin yalnızca bir bölümü modellendi. İstatistikler kaydedilen metnin tamamına aittir.</p>}
        </Block>
      )}
      {data.embeddingError && <Block title="Anlamsal vektör durumu"><p className="text-[15px] text-white/55">{data.embeddingError}</p></Block>}
      <SimilarityBlock title="Metin benzerliği" matches={data.closestMatch ? [data.closestMatch] : []}
        emptyText={data.reference?.status === 'unavailable' ? 'Referans metin deposu henüz yapılandırılmadı; metin benzerliği hesaplanmadı.' : 'Metin, bilinen sayfalarla belirgin bir benzerlik göstermiyor.'} />

      <Block title="Bulgular">
        <FindingList findings={module.findings} />
      </Block>
    </div>
  );
}

/* ------------------------------------------------------------------ */

export function HtmlDetails({ module, assessed }: { module: HtmlModuleResult; assessed?: boolean }) {
  if (module.status !== 'completed' || !module.data) return <ModuleUnavailable module={module} assessed={assessed} />;
  const data = module.data;
  return (
    <div className="space-y-6">
      <Block title="Yapı sinyalleri" aside={<span className="text-[13px] text-white/50">Sayfa başlığı: <span className="font-semibold text-white/80">{data.title ?? 'yok'}</span></span>}>
        <div className="overflow-x-auto rounded-xl border border-white/12 bg-black/30">
          <table className="w-full text-left text-[15px]">
            <caption className="sr-only">HTML yapısında incelenen sinyaller</caption>
            <thead className="bg-white/[0.05] text-[13px] text-white/60">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-bold">Sinyal</th>
                <th scope="col" className="px-4 py-2.5 font-bold">Değer</th>
                <th scope="col" className="px-4 py-2.5 font-bold">Durum</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/10">
              {data.signals.map((signal) => (
                <tr key={signal.label}>
                  <th scope="row" className="px-4 py-3 font-semibold text-white">{signal.label}</th>
                  <td className="px-4 py-3 font-mono text-[14px] text-white/80 break-all">{signal.value}</td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {signal.flagged ? (
                      <span className="inline-flex items-center gap-1.5 text-[13px] font-bold text-amber-300">
                        <Flag aria-hidden className="size-4" /> Dikkat
                      </span>
                    ) : (
                      <span className="text-[13px] font-semibold text-white/50">Gözlem</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>

      {data.structure && (
        <Block title="DOM yapısı">
          <Facts items={[
            { label: 'Saklanan düğüm', value: formatNumber(data.structure.storedNodeCount) },
            { label: 'Yapı kapsamı', value: data.structure.truncated ? 'Sınırlandırılmış yapı' : 'İncelenen yapının tamamı' },
          ]} />
          <p className="mt-3 text-[14px] text-white/50">Etiket ağacı karşılaştırma için kaydedildi. Form ve bağlantı gözlemleri JavaScript ile yapılan tüm gönderimleri kapsamaz.</p>
        </Block>
      )}
      <SimilarityBlock title="Yapısal benzerlik" matches={data.closestMatch ? [data.closestMatch] : []}
        emptyText={data.reference?.status === 'unavailable' ? 'Referans DOM deposu henüz yapılandırılmadı; yapısal benzerlik hesaplanmadı.' : 'HTML yapısı, bilinen sayfalarla belirgin bir benzerlik göstermiyor.'} />

      <Block title="Bulgular">
        <FindingList findings={module.findings} />
      </Block>
    </div>
  );
}
