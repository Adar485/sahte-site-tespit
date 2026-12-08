# Türkiye popüler site adayları ve phishing veri toplama

Bu çalışma 2.000 CrUX Türkiye popüler site adayı ile PhishTank'tan seçilmiş
2.000 phishing URL'si için hazırlanmıştır. Kesin ilk 2.000 ziyaret sıralaması
iddiası yoktur. CrUX yalnızca popülerlik gruplarını verir; grup içi seçim
alan adının SHA-256 değerine göre tekrarlanabilir biçimde yapılır. Kullanıcı
bu kapsamı onaylamıştır. Kaynak ayı 2026-10, indirme tarihi 2026-12-02'dir.

## Kayıtların yeri

Yerel kök: data/turkey_dataset_20261202/ (Git tarafından dışlanır).

- sources/: ham kaynak dosyaları, kaynak adresleri, indirme tarihleri ve özetler.
- dataset_manifest.json: seçim yöntemi ve toplamlar.
- samples.jsonl: 2.000 ülke adayı + 2.000 phishing kaydının kimlik ve etiket bilgileri.
- url_features.jsonl: her seçilmiş URL için mevcut URL modülünün gerçek çıktısı.
- samples/<sample_id>/artifacts/: screenshot.png, page.html, visible_text.txt.
- samples/<sample_id>/raw_features.json: dört modülün tam çıktısı; vektör ve DOM dahil.
- samples/<sample_id>/api_result.json: sonuç API'sinin sunumu.
- samples/<sample_id>/state.json: devam bilgisi, kaynak etiketi ve kalite kontrolü.
- collection_report.json: tamamlanan/eksik/bekleyen kayıt sayıları.

Her örnek bir toplama zamanındaki sayfa kaydıdır. URL listesi seçilmiş olması,
ekran görüntüsü/HTML/metnin alınmış olduğu anlamına gelmez. Ham kaynak ve
seçilmiş URL sayıları ile tamamlanmış sayfa sayıları ayrı raporlanır.

## Etiketler

Popüler ülke adayları label=null ile tutulur; otomatik olarak güvenilir=0 yapılmaz.
Resmî alan adı ve içerik doğrulamasından sonra etiket veya referans onayı verilir.
Phishing kayıtları, indirilen PhishTank dosyasında verified=yes/online=yes olan
kayıtlardan seçilir; label=1, kaynak kimliği ve doğrulama zamanı saklanır.
Bu kaynak etiketi sayfanın hâlâ aynı phishing içeriğini sunduğunu garanti etmez;
yakalanan içerik ayrıca gözden geçirilmelidir. Her iki sınıf için de otomatik
training onayı verilmez. Şüpheli, CAPTCHA/hata/boş sayfalar ayrıca işaretlenir.

## Toplama

Önce baslat.bat ile mevcut uygulamanın backend'ini açıp açık bırakın.
Komutlar backend klasöründe, uygulamanın Python çalıştırıcısıyla yürütülür:

    python -m scripts.collect_dataset prepare
    python -m scripts.collect_dataset collect --limit 50 --concurrency 2
    python -m scripts.collect_dataset status
    python -m scripts.collect_dataset collect --concurrency 2

prepare aynı seçim varsa yeniden kullanılabilir; farklı seçimle aynı kökün
üstüne yazmayı reddeder. collect arşivlenmiş örnekleri tekrar ziyaret etmez.
API'ye gönderilmiş yarım işler saklanan analysis_id üzerinden sürdürülür.
Hata olduğunda status kontrol edilip collect tekrar çalıştırılabilir.

Sayfa yakalama uygulamanın mevcut Playwright, ağ politikası, TLS kontrolü ve
Chromium sandbox ayarlarıyla yapılır. Parola/form girişi veya CAPTCHA çözme yoktur.
Dört modül API arka planında çalışır. Sonra yalnızca bu koleksiyonun oluşturduğu
geçici analiz kimliğinin dosyaları ve tam MySQL özellikleri arşivlenir. Dosya
kopyaları özetle doğrulandıktan sonra yalnızca o geçici API kaydı silinir.
Önceden var olan kullanıcı analizleri değiştirilmez.

Aynı anda en fazla iki örnek işlenir. 5 GB'tan az boş disk alanı kalırsa veya
belirgin tarayıcı/depolama altyapısı hatası görülürse koleksiyon durdurulur.
Erişilemeyen sayfalar saklanır ve tamamlanmış gibi sayılmaz. Bu aşama model
öğretmez; ülke adaylarını otomatik referans kabul etmez; risk puanı üretmez.

## Kaynaklar

- Google CrUX açıklaması: https://developer.chrome.com/docs/crux/
- CrUX dökümü: https://github.com/zakird/crux-top-lists
- PhishTank dosya biçimi: https://phishtank.org/developer_info.php
- NetAPI Türkiye ilk 1.000 aday listesi ayrıca başlangıç kaynağı olarak saklandı;
  nihai 2.000 seçiminde kullanılmadı. Yöntemi: https://netapi.com/top-websites/tr/

Kaynakların özetleri ve tam indirme adresleri sources klasöründeki manifestlerde
saklanır. CrUX dosyası Git blob SHA-1 ve SHA-256 ile doğrulanmıştır.

## Çevrimdışı kalite denetimi

`python -m scripts.audit_dataset` komutu mevcut dosyaların SHA-256/boyutlarını,
PNG bütünlüğünü, metin kaynak özetlerini, vektör boyut/norm/model sürümlerini
ve içerik inceleme işaretlerini kontrol eder. Veri deposunun `audit/` klasöründe
sınıf dağılımı, teknik ayırma listesi, inceleme kuyrukları ve birebir
metin/görüntü/DOM tekrar grupları üretilir. Standart Python kütüphanesiyle
ağ ve veritabanı bağlantısı olmadan çalışır. Ham yakalamaları veya etiketleri
değiştirmez, eğitim onayı vermez. `audit/KONTROL_RAPORU.txt` 5 Aralık
kontrolünün okunabilir raporudur. Manuel görsel ön inceleme ayrı dosyalardadır.

## Resmî alan adı ve referans incelemesi (7 Aralık)

`data/verification_20261207/` altında resmî dizin kaynakları ve manuel snapshot
incelemesi saklanır. `approved_reference_snapshots.jsonl` yalnızca incelenmiş
54 sayfa kaydının dört modül özelliklerini, dosya özetlerini ve kaynak kanıtlarını
eşleştirir. Bu bir eğitim etiketi veya URL izin listesi değildir; uygulamanın
çalışan motoruna henüz aktarılmamıştır. `scripts/reference_review.py`, kaynak
otoritesi/hash'i, manuel karar, hedef alan adı, arşiv bütünlüğü ve model
uyumunu doğrulamadan referans dışa aktarmaz.

Güncel 20 adreslik phishing pilotu ve iki kontrol sayfası ayrı dizinlerdedir.
Detaylar `data/verification_20261207/KONTROL_SONUCU.txt` raporundadır.

## Arşivden dört modül pilotu: LNU-Phish snippet

`data/lnu_archive_pilot/` altında yazarların yayımladığı küçük arşiv, kaynak
sayfası, lisans/atıf bilgisi ve yayımlanan SHA-256 değeri korunur. Arşiv
doğrulanmıştır. Yayımlanan 100 örnek açıklamasına karşılık JSON metaverisinde
59 meşru + 40 phishing = 99 kayıt ve bunlarla eşleşen 99 görüntü bulunmuştur.

Yerel paketler için `requirements-archive.txt` kullanılabilir. Backend
klasöründen, indirilmiş arşiv ve kontrol özeti mevcutken:

    python -m scripts.unpack_lnu_snippet
    python -m scripts.process_lnu_snippet

İki komut da `--root` ile başka bir yerel kökü kabul eder. Çıkarma komutu arşiv
yollarını, symlink/Windows özel adlarını, boyutları ve dosya türlerini sınırlar.
Arşiv şifresi yayıncının kaynak sayfasında verilmiştir. HTML/JS çalıştırılmaz;
eski URL'lere gidilmez. Özellik çıkarımı yerel DINOv2/MiniLM ağırlıklarıyla
çevrimdışı yapılır; backend veya MySQL'in açık olması gerekmez.

HTML'den çıkarılan metin statik bir yaklaşımdır; Playwright görünür metni
olarak sunulmaz. DOM kaynağı arşivlenmiş HTML'dir. Kaynak etiketleri 2019'daki
veri toplamasına aittir; güncel sayfa güvenliği değildir.

Meşru kaynak URL'lerinde şema eksik, phishing URL'lerinde açıktır. Bu biçim
farkının sınıf etiketini ele vermemesi için her iki sınıfta şema kaldırılıp
aynı URL ayrıştırıcısı kullanılır. Varsayılan HTTPS gözlemlenmiş bir güvenlik
bilgisi değildir. `archive_candidate_inputs` dışa aktarımında HTTPS/HTTP/TLS
özellikleri ile kaynak adı, dosya yolu ve metaveri sınıf işaretleri bulunmaz.
Görüntü boyutu/sayfa türü farklarının olası etkisi ayrıca incelenmelidir.

99 kayıtta işlem yapıldı; 57 meşru + 35 phishing kaydında dört modül
tamamlandı. Teknik eksikler, içerik incelemesi ve birebir tekrar ayırımı
sonrasında 54 meşru + 28 phishing = 82 benzersiz inceleme adayı saklandı.
Bu adaylara eğitim veya referans onayı verilmedi.

Önemli çıktılar: `pilot_summary.json`, `review_summary.json`,
`reviewed_sample_index.jsonl`, `candidate_features.jsonl`,
`candidate_feature_summary.json`, `technical_quarantine.jsonl`,
`content_review_hold.jsonl`, `duplicate_groups.jsonl`, `visual_review/`.
`candidate_features.jsonl`, 40 sayısal özellik ile ayrı 384 boyutlu görsel ve
384 boyutlu metin vektörlerini içerir. Bu dosya otomatik XGBoost eğitimi veya
çalışan karar motoru değildir. Tam sonuç `data/lnu_archive_pilot/PILOT_RAPORU.txt`
dosyasındadır. Ham/işlenmiş veri Git tarafından dışlanır; yayıncının atıf ve
lisans koşulları kaynak dosyalarında saklanmıştır.
