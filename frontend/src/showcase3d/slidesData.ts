export type SlideId = 'url' | 'visual' | 'syntax' | 'engine';

export interface SlideModeOption {
  id: string;
  label: string;
  accentHex: string;
  secondaryHex: string;
  finishLabel: string;
  metalness: number;
  roughness: number;
  emissiveIntensity: number;
}

export interface SlideSpecItem {
  label: string;
  value: string;
}

export interface ShowcaseSlide {
  id: SlideId;
  indexLabel: string;
  navLabel: string;
  watermark: string;
  eyebrow: string;
  titleTop: string;
  titleBottom: string;
  description: string;
  bgGradient: string;
  auraPrimary: string;
  auraSecondary: string;
  specs: [SlideSpecItem, SlideSpecItem, SlideSpecItem];
  modeHeading: string;
  modes: [SlideModeOption, SlideModeOption, SlideModeOption];
}

export const SHOWCASE_SLIDES: ShowcaseSlide[] = [
  {
    id: 'url',
    indexLabel: '01',
    navLabel: 'URL Kalkanı',
    watermark: 'SHIELD',
    eyebrow: 'MODÜL 01 · ADRES ANALİZİ',
    titleTop: 'Domain',
    titleBottom: 'Shield',
    description:
      'Şüpheli alan adlarını Unicode homograph saldırıları, Punycode maskeleme ve referans marka benzerliklerine karşı milisaniyeler içinde tarar.',
    bgGradient: 'radial-gradient(circle at 55% 45%, #0e2a4d 0%, #071326 48%, #030812 100%)',
    auraPrimary: '#19b3a2',
    auraSecondary: '#2f55f0',
    specs: [
      { label: 'Algoritmalar', value: 'Levenshtein · Jaro-Winkler' },
      { label: 'Karakter Denetimi', value: 'IDN / Unicode & Punycode' },
      { label: 'Yapısal Sinyal', value: 'Alt Alan · Yönlendirme · HTTPS' },
    ],
    modeHeading: 'İNCELEME KATMANI',
    modes: [
      {
        id: 'homograph',
        label: 'Homograph',
        accentHex: '#19b3a2',
        secondaryHex: '#3b82f6',
        finishLabel: 'Safir Kristal & Turkuaz Çekirdek',
        metalness: 0.72,
        roughness: 0.16,
        emissiveIntensity: 1.15,
      },
      {
        id: 'structural',
        label: 'Yapısal',
        accentHex: '#60a5fa',
        secondaryHex: '#93c5fd',
        finishLabel: 'Fırçalanmış Titanyum & Buz Mavisi',
        metalness: 0.92,
        roughness: 0.22,
        emissiveIntensity: 0.85,
      },
      {
        id: 'reference',
        label: 'Referans',
        accentHex: '#f0a21a',
        secondaryHex: '#19b3a2',
        finishLabel: 'Altın Alaşım & Hızlı Eşleşme',
        metalness: 0.88,
        roughness: 0.18,
        emissiveIntensity: 1.05,
      },
    ],
  },
  {
    id: 'visual',
    indexLabel: '02',
    navLabel: 'Görsel Tarama',
    watermark: 'VISION',
    eyebrow: 'MODÜL 02 · GÖRSEL KARŞILAŞTIRMA',
    titleTop: 'Visual',
    titleBottom: 'Scanner',
    description:
      'Playwright ile yakalanan tam ekran sayfa görüntüsünü OpenCV, pHash ve SSIM metrikleriyle bilinen sahte ve meşru tasarımlarla karşılaştırır.',
    bgGradient: 'radial-gradient(circle at 55% 45%, #3d0f1b 0%, #1d070e 48%, #090306 100%)',
    auraPrimary: '#ee6352',
    auraSecondary: '#f0a21a',
    specs: [
      { label: 'Sayfa Yakalama', value: 'Playwright · Headless Chromium' },
      { label: 'Algısal Ölçüm', value: 'pHash & SSIM Yapısal Skor' },
      { label: 'Görüntü İşleme', value: 'OpenCV Normalize Kare' },
    ],
    modeHeading: 'TARAMA MODU',
    modes: [
      {
        id: 'phash',
        label: 'pHash',
        accentHex: '#ee6352',
        secondaryHex: '#fb7185',
        finishLabel: 'Yakut Optik & Lazer Tarama',
        metalness: 0.78,
        roughness: 0.14,
        emissiveIntensity: 1.25,
      },
      {
        id: 'ssim',
        label: 'SSIM',
        accentHex: '#f59e0b',
        secondaryHex: '#ee6352',
        finishLabel: 'Kehribar Prizma & Izgara Analizi',
        metalness: 0.84,
        roughness: 0.18,
        emissiveIntensity: 1.05,
      },
      {
        id: 'infrared',
        label: 'Spektral',
        accentHex: '#e879f9',
        secondaryHex: '#38bdf8',
        finishLabel: 'Krom Lens & Spektral Kontrast',
        metalness: 0.9,
        roughness: 0.12,
        emissiveIntensity: 1.3,
      },
    ],
  },
  {
    id: 'syntax',
    indexLabel: '03',
    navLabel: 'Metin & DOM',
    watermark: 'SYNTAX',
    eyebrow: 'MODÜL 03 · METİN VE HTML AĞACI',
    titleTop: 'Neural',
    titleBottom: 'Syntax',
    description:
      'Sayfa metnindeki aciliyet ve kimlik avı ifadelerini TF-IDF ile vektörleştirir; HTML yapısını APTED Tree Edit Distance ile çözümler.',
    bgGradient: 'radial-gradient(circle at 55% 45%, #093330 0%, #041918 48%, #02090a 100%)',
    auraPrimary: '#19b3a2',
    auraSecondary: '#23a26a',
    specs: [
      { label: 'Metin Analizi', value: 'TF-IDF · Kosinüs Benzerliği' },
      { label: 'DOM Karşılaştırma', value: 'APTED · Tree Edit Distance' },
      { label: 'Tehdit Odakları', value: 'Gizli Form · Harici Aksiyon' },
    ],
    modeHeading: 'YAPISAL KATMAN',
    modes: [
      {
        id: 'tfidf',
        label: 'TF-IDF',
        accentHex: '#19b3a2',
        secondaryHex: '#2dd4bf',
        finishLabel: 'Zümrüt Kafes & Anlamsal Vektör',
        metalness: 0.68,
        roughness: 0.15,
        emissiveIntensity: 1.15,
      },
      {
        id: 'dom',
        label: 'DOM Ağacı',
        accentHex: '#23a26a',
        secondaryHex: '#34d399',
        finishLabel: 'Yeşim Düğüm & Ağaç Topolojisi',
        metalness: 0.82,
        roughness: 0.2,
        emissiveIntensity: 0.95,
      },
      {
        id: 'forms',
        label: 'Form Denetimi',
        accentHex: '#38bdf8',
        secondaryHex: '#19b3a2',
        finishLabel: 'Cam Şebeke & Veri Akış İzleme',
        metalness: 0.75,
        roughness: 0.12,
        emissiveIntensity: 1.2,
      },
    ],
  },
  {
    id: 'engine',
    indexLabel: '04',
    navLabel: 'XGBoost Motoru',
    watermark: 'ENGINE',
    eyebrow: 'MODÜL 04 · BİRLEŞİK KARAR MOTORU',
    titleTop: 'XGBoost',
    titleBottom: 'Verdict',
    description:
      'URL, görsel, metin ve DOM modüllerinden gelen tüm sayısal sinyalleri XGBoost karar ağaçlarında birleştirip güvenilir risk değerlendirmesi üretir.',
    bgGradient: 'radial-gradient(circle at 55% 45%, #1d2332 0%, #0d1018 48%, #05060a 100%)',
    auraPrimary: '#f0a21a',
    auraSecondary: '#19b3a2',
    specs: [
      { label: 'Karar Modeli', value: 'XGBoost Gradient Boosting' },
      { label: 'Risk Sınıfları', value: 'Düşük · Şüpheli · Yüksek Risk' },
      { label: 'Kalıcı Altyapı', value: 'FastAPI · MySQL Geçmiş' },
    ],
    modeHeading: 'RİSK PROFİLİ',
    modes: [
      {
        id: 'low',
        label: 'Düşük Risk',
        accentHex: '#23a26a',
        secondaryHex: '#19b3a2',
        finishLabel: 'Zümrüt Doğrulama & Güvenli Durum',
        metalness: 0.78,
        roughness: 0.14,
        emissiveIntensity: 1.1,
      },
      {
        id: 'suspicious',
        label: 'Şüpheli',
        accentHex: '#f0a21a',
        secondaryHex: '#fbbf24',
        finishLabel: 'Kehribar Uyarı & Çelişkili Bulgu',
        metalness: 0.85,
        roughness: 0.16,
        emissiveIntensity: 1.2,
      },
      {
        id: 'high',
        label: 'Yüksek Risk',
        accentHex: '#ee6352',
        secondaryHex: '#f43f5e',
        finishLabel: 'Kızıl Alarm & Phishing Sinyali',
        metalness: 0.82,
        roughness: 0.15,
        emissiveIntensity: 1.4,
      },
    ],
  },
];
