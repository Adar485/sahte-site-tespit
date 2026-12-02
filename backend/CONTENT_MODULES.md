# Metin ve HTML/DOM modülleri

İki modül de Playwright tarafından aynı ziyaret sırasında kaydedilen dosyaları
kullanır. Yeniden HTTP isteği, DNS sorgusu veya JavaScript çalıştırma yapmaz.
CaptureManager, görüntü incelemesinin ardından HTML ve metin sonuçlarını kaydeder.
Ağır model işlemleri sırasında açık bir veritabanı işlemi tutulmaz. Bir modülün
başarısız olması diğer modüllerin sonuçlarını silmez.

## Kurulum ve kontrol

DINOv2 için PyTorch/Transformers zaten kuruluysa yeni Python paketi gerekmez.
Aksi durumda backend klasöründe, backend'i çalıştıran Python ile:

```powershell
python -m pip install -r requirements-content.txt
python -m scripts.download_text_model
python -m scripts.check_content
```

MiniLM bu bilgisayarda `models/text-minilm` klasörüne indirilmiştir. Git bu
klasörü dışlar; ekip arkadaşları aynı indirme komutuyla edinmelidir. API isteği
veya backend açılışı model indirmez. Eksik paket/model, metin istatistiklerini
engellemez; embeddingStatus=unavailable ve açıklaması saklanır/gösterilir.

Ayarlar: TEXT_ENABLED=true, HTML_ENABLED=true,
TEXT_MODEL_DIR=../models/text-minilm. Bunlar varsayılandır; .env değiştirilmesi gerekmez.

## Metin

- Unicode NFKC, kontrol karakterlerini temizleme, boşlukları birleştirme.
- Kelime/karakter/rakam/ünlem sayıları, büyük harf oranı, Türkçe/İngilizce aciliyet,
  kimlik bilgisi, ödeme ve ödül ifade sayımları. Sözcük kuralları açıklanabilir
  gözlemlerdir; güvenilir sayfalarda da bulunabilirler. İfade listesi sınırlıdır.
- Dil, yalnızca HTML lang bildirimi varsa ondan alınır. Bu dil tespiti veya
  güvenilirlik ölçümü değildir; bildirim yoksa Belirlenemedi gösterilir.
- Model: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2,
  revizyon e8f8c211226b894fcb81acc59f3b34ba3efd5f42, CPU/eval/inference_mode.
- Yerel Safetensors; tüm tokenizer/config/weight dosyaları sabit kaynak
  özetleriyle doğrulanır. Remote code kapalıdır, dosyalar bir kez yüklenir.
- İlk 50.000 temiz karakter tokenize edilir. En fazla 16 adet 126 içerik token'ı
  içeren, özel token'larla 128'e ulaşan pencere işlenir. Her pencerede modelin
  mean pooling yaklaşımı kullanılır; token sayısıyla ağırlıklı birleşimden sonra
  384 boyutlu vektöre L2 normalizasyon uygulanır. Uzunluk sınırları ve kullanılan
  kapsam embedding metadata'sında saklanır. Tam belge vektörü olduğu iddia edilmez.
- Referanslar aynı model revizyonu ve preprocessingVersion ile hazırlanmalıdır.
  Bu model phishing sınıflandırıcısı değildir ve bu projede yeniden eğitilmemiştir.

Model kaynağı ve pooling yöntemi:
https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

## HTML/DOM

- Python HTMLParser ile render edilmiş HTML incelenir; scriptler çalıştırılmaz.
- Form sayısı, parola/gizli girdi sayısı, form hedefinin kayıtlı alan adı,
  HTTP/parola ve GET/parola gözlemleri; bağlantı/iframe/script sayıları.
- Relative URL, ilk geçerli base href, boş form action ve input form=id ilişkisi
  ele alınır. Bilinen public suffix'lerde subdomain'ler aynı kayıtlı alan adıyla
  değerlendirilir. Bilinmeyen suffix'lerde tam host karşılaştırılır. Ağ kullanılmaz.
- DOM etiketleri ve parent-index ağacı, etiket sayımları ve SHA256 tam yapı izi.
  SHA256 bulanık benzerlik ya da risk puanı değildir. Gelecek yapısal karşılaştırma
  için ham etiket ağacı saklanır; TED/referans eşleştirmesi henüz çalıştırılmaz.
- En fazla 50.000 HTML düğümü ve 128 seviye; saklanan ağaç en fazla 4.999 gerçek
  düğüm ve bir sanal kök içerir. Form ayrıntıları ilk 50 kayıtla sınırlıdır.
  Sınırlar uygulandığında flags ve açıklamalar gösterilir. İstatistikler de
  durdurulan çözümlemenin kapsadığı HTML'ye aittir.
- input value/name veya action query saklanmaz; yalnızca sınırlı türetilmiş
  bilgiler tutulur. DOM ağacı öznitelik ve metin içermez. HTML iframe içinde
  gösterilmez ve arayüze ham HTML gönderilmez.
- Statik yapı, JavaScript'in tüm event-handler/form gönderim davranışlarını
  veya tarayıcının tüm hatalı-HTML düzeltmelerini modellemez.

## Saklama ve API

Mevcut analysis_modules tablosundaki text/html JSON features kullanılır; şema
değişikliği yoktur. Metin vektörü ve DOM ağacı MySQL'de saklanır. API, vector ve
domTree alanlarını çıkarıp arayüz için metadata/özellik/bulgu gönderir. Metin
alıntısı düz metin olarak React tarafından kaçışlanır.

Referans deposu yokken closestMatch=null ve reference.reason=not_configured.
Benzerlik/olasılık uydurulmaz. Dört özellik modülü tamamlanabilse bile XGBoost
çalışmadığından ana kayıt partial kalır; risk_level, risk_score ve classifier
model_version NULL olur. Eski kayıtlar otomatik yeniden hesaplanmaz.

## Test

```powershell
python -m pytest -q tests/test_content.py tests/test_visual.py tests/test_api.py --basetemp=.pytest_work/content
python -m scripts.check_content
```

Birim/entegrasyon testleri kontrollü embedding ve SQLite ile dosya hataları,
boş metin, Türkçe metin, ifade sınırları, HTML form/link çözümlemesi, sınırlar,
modül hatalarının yalıtılması ve DB/API/history akışını kontrol eder.
check_content gerçek yerel modeli, 384 boyut, birim norm ve tekrarlı çıkarım
tutarlılığı ile kontrol eder. Bunlar phishing doğruluk ölçümleri değildir.


## 2026-12-02 doğrulaması

MiniLM modeli tamamen indirildi; sabit revizyon ve dosya özetleri doğrulandı.
42 içerik/görsel/API testi ve gerçek modelle 3 test geçti (45 backend testi).
Gerçek model testleri Türkçe vektör, tekrar tutarlılığı, çok dilli anlamsal
sıralama ve 16 pencere uzunluk sınırını kapsadı. Mevcut 4 frontend testi geçti.
Gerçek MiniLM + MySQL kayıt/result/history kontrolü geçti. Geçici kayıtlar ve
dosyalar kaldırıldı; önceki tablo sayıları [2, 4, 1] korundu. Yarım indirme
parçaları temizlendi. Test çalıştırıcısı Python 3.12.10, CPU PyTorch 2.6.0 ve
Transformers 4.51.3 kullandı; kullanıcı Python 3.10 çalıştırıcısı bu oturumda
çalıştırılamadı. Bu doğrulama canlı tarayıcı UI testi veya phishing doğruluk
ölçümü içermez. Model ve modüller risk sınıflandırması yapmaz.
