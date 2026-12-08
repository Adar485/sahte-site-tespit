# XGBoost eğitim hazırlığı

Bu aşamada yalnızca kaynak kodu yazıldı. Veri arşivi yeniden açılmadı, karantinadaki dosyalar işlenmedi ve gerçek model eğitimi başlatılmadı. Eğitim kodu backend açılınca kendiliğinden çalışmaz. Defender taramasının ve veri kaynağının değerlendirilmesi tamamlanmadan mevcut arşivle işlem sürdürülmemelidir.

## 1. Ortak özellik şeması

`app/ml/features.py`, dört modülün mevcut JSON çıktılarını aynı sırada **812 sayısal alana** dönüştürür:

| Bölüm | Alan sayısı |
| --- | ---: |
| URL özellikleri | 12 |
| Metin sayımları ve oranları | 9 |
| HTML/DOM sayımları ve oranları | 19 |
| DINOv2 görsel vektörü | 384 |
| MiniLM metin vektörü | 384 |
| Modül kullanılabilirlik işaretleri | 4 |

Şema sürümü `four-module-numeric-v1`. Alan adları ve sırası `feature_names()` ile üretilir. Şema ve sabit model kimlikleri SHA256 ile kayıt altına alınır. Görsel ve metin vektörlerinde boyut, sonlu sayılar, birim norm, model revizyonu, ön işleme sürümü ve ağırlık özeti kontrol edilir.

Kaynak etiketi, marka adı, URL metni, veri kümesi adı, dosya yolu, referans benzerliği ve ham HTML sayısal girdiye eklenmez. İlk sürümde `usesHttps` ve HTTP/TLS özellikleri de dışarıda tutulur. Bu karar bir özelliğin hiçbir zaman yararlı olmayacağı iddiası değildir; farklı kaynakların toplama biçiminden kolay bir kestirme öğrenilmesini sınırlayan başlangıç politikasıdır. Politika değişirse şema sürümü değişmeli ve model yeniden eğitilmelidir.

### Eksik sonuçlar

- Varsayılan eğitim yalnızca dört modülü tamamlanmış örnekleri kabul eder. URL modülü her durumda zorunludur.
- Deneysel `--allow-partial` seçeneğinde kullanılamayan modülün alanları `null`, kullanılabilirlik işareti `0` olur. XGBoost matrisinde `null`, eksik değer olan `NaN` olarak aktarılır.
- Bir özelliğin gerçek `0` değeri ile bulunamayan `null` değeri ayrıdır. Eksik modül düşük risk anlamına gelmez.
- Metin vektörü yoksa metin modülünün tamamı eksik sayılır; sadece sayımlarla tamamlanmış gibi işaretlenmez. Yanlış sürümlü veya bozuk bir vektör ise açık hata üretir.
- Gelecekte kısmi analizle tahmin yapılacaksa o eksiklik örüntüsü eğitimde temsil edilmeli ve ayrıca değerlendirilmelidir. Eğitim raporu gözlenen kullanılabilirlik örüntülerini kaydeder. Bu çalışma canlı tahmin yoluna otomatik bir eksik modül desteği eklemez.

## 2. Eğitim örneğinin onayı ve girdi biçimi

Hazırlama komutu yalnızca açıkça belirtilen UTF-8 `.jsonl` dosyasını okur; dizin taramaz, arşiv açmaz ve JSON içindeki yolları takip etmez. Her satır bir JSON nesnesidir. Kaynak kayıtlarının asgari alanları:

| Alan | Anlamı |
| --- | --- |
| `sample_id` | Benzersiz örnek kimliği |
| `label` | Tam sayı: `0` meşru, `1` phishing |
| `training_approved` | İnceleme sonrasında açıkça `true` olmalı |
| `content_review` | İnceleme sonrasında `approved` olmalı |
| `label_evidence` | Etiketin kaynağı ve doğrulama açıklaması |
| `technical_issues` | Çözülmemiş hata bulunmamalı |
| `capture_profile` | Yakalama boyutu, metin üretme yöntemi ve sürümlerini tanımlayan tutarlı profil |
| `source_partition` | Yayıncı ayrımı için `trainval` veya `test` |
| `group.registered_domain` | Doğrulanmış kayıtlı alan adı; IP örnekleri için doğrulanmış IP grubu |
| `group.normalized_url` | Kullanıcı bilgisi içermeyen normalize edilmiş HTTP/HTTPS URL |
| `group.screenshot_sha256` | Varsa ekran görüntüsünün tam SHA256 değeri |
| `group.text_sha256` | Varsa temizlenmiş metnin tam SHA256 değeri |
| `group.content_cluster` | Varsa ayrıca doğrulanmış benzer içerik/kampanya grubu |
| `modules` | `url`, `visual`, `text`, `html` için mevcut `status` ve `data` çıktıları |

Etiket/kullanım onayları kod tarafından oluşturulmaz. Eski pilotun `training_approved: false` kayıtları bu akışa doğrudan kabul edilmez. Buradaki onay alanları inceleme kaydıdır; zararlı yazılım taraması veya dosyaların güvenli olduğuna dair sertifika değildir.

Tek bir eğitim çalışmasında birden fazla `capture_profile` kabul edilmez. Phish360'ın 1280x960 statik arşiv metni ile 1366x768 canlı tarayıcı yakalamaları yalnızca profil adını değiştirerek eşdeğer sayılamaz; yöntem farkı ayrıca incelenmelidir.

## 3. Eğitim, doğrulama ve test ayrımı

`app/ml/splitting.py`, bölmeden önce bağlantılı grupları oluşturur. Aynı kayıtlı alan adına, normalize URL'ye, verilen ekran görüntüsü/metin özetine, içerik kümesine veya aynı sayısal girdiye sahip örnekler birlikte tutulur. Bağlantılar geçişlidir: A ile B alan adı, B ile C içerik nedeniyle bağlıysa üçü de aynı grupta kalır.

URL karşılaştırmasında alan adı harf büyüklüğü, standart port ve fragment farkları ortaklaştırılır. HTTP ile HTTPS veya farklı yollar aynı URL diye silinmez; aynı alan adı grubu zaten birlikte tutulur. Aynı normalize URL için çelişen etiketler hata üretir. Alan adı eksikse son iki etiketten tahmin yapılmaz; doğru grup bilgisi gerekir.

İki çalışma biçimi vardır:

- **`publisher` (varsayılan):** Yayıncının test örnekleri daima testte kalır. Bu örneklere bağlı trainval örnekleri de teste taşınır. Kalan gruplar yaklaşık 70:15 oranında eğitim/doğrulama arasında paylaştırılır. Böylece yayıncının özgün test kümesine ek örnekler gelebilir; sonuç birebir özgün benchmark sonucu diye sunulmamalıdır.
- **`grouped`:** Tüm gruplar yaklaşık %70 eğitim, %15 doğrulama, %15 test hedefleriyle yeniden ayrılır. Yayıncının test örnekleri bu modda yeniden atanabilir; yalnızca açıkça seçilen bağımsız deneylerde kullanılmalıdır.

Her bölümde iki sınıf bulunması zorunludur. Grup bütünlüğü önceliklidir; yüzdeler kesin kota değildir. Yeterli bağımsız grup yoksa işlem hata verir, sızıntılı rastgele ayırmaya dönmez. Sabit seed ve örnek sıralamasıyla aynı girdi aynı ayrımı üretir.

Tam özetler yalnızca birebir tekrarları yakalar. Benzer görselleri, aynı kampanyanın değiştirilmiş sayfalarını veya marka açısından genellemeyi otomatik çözmüş sayılmayız. Böyle durumlar için doğrulanmış `content_cluster` ve ek inceleme gerekir. Kaynak dağılımı, dil, sayfa türü ve meşru giriş sayfalarının temsili ayrıca değerlendirilmelidir.

## 4. Hazırlama ve ileride eğitim çalıştırma

Aşağıdaki komutlar `backend` klasöründen çalıştırılır. Bu belge hazırlanırken gerçek veri üzerinde çalıştırılmadılar.

Önce incelenmiş özellik JSONL dosyasını yeni bir çıktı klasörüne hazırla:

```powershell
python -m scripts.prepare_training --input "ONAYLANMIS_OZELLIKLER.jsonl" --output "var/training/hazirlik_01" --split-mode publisher
```

Komut `dataset.json`, `schema.json` ve `split_manifest.json` üretir. Kaynak etiketleri ve gruplama bilgileri sayısal özelliklerden ayrı tutulur. Mevcut çıktı klasörünün üzerine yazılmaz.

Eğitime geçme kararı verildiğinde gerekli ayrı paket listesi:

```powershell
python -m pip install -r requirements-training.txt
```

Ardından ancak açık `--run-training` seçeneği ile:

```powershell
python -m scripts.train_xgboost --input "var/training/hazirlik_01/dataset.json" --output "var/training/deney_01" --run-training
```

Bu komut backend başlangıcına, `baslat.bat` dosyasına veya API'ye bağlanmadı. Çıktılar `backend/var/` altında tutulursa mevcut Git kuralı tarafından dışlanır. Başka konum seçilirse Git dışlama kuralı ayrıca kontrol edilmelidir.

## 5. XGBoost ve değerlendirme politikası

`app/ml/training.py` yerel CPU'da iki iş parçacığı ve native XGBoost API'siyle çalışacak şekilde hazırlandı. Başlangıçta sabit parametreler kullanır; bu parametreler veri üzerinde optimize edildiği iddiası taşımaz.

Sınıf ağırlığı sadece eğitim bölümünün sınıf sayılarından hesaplanır. Erken durdurma için yalnızca doğrulama bölümü kullanılır. Phishing karar eşiği doğrulama F1 değerinden seçilir; eşit sonuçlarda daha yüksek eşik tercih edilir. Test bölümü bu iki karar tamamlandıktan sonra değerlendirilir. En iyi iterasyona kadar olan ağaçlar kullanılır; tahminde kullanılması gereken iterasyon aralığı kaydedilir.

Precision, recall, F1, doğruluk, yanlış pozitif/negatif oranı, ROC-AUC, average precision ve log loss raporlanır. Karışıklık matrisi satırları gerçek, sütunları tahmin edilen sınıftır; sıra `[meşru, phishing]` şeklindedir. Average precision basamaklı precision-recall özetidir; trapezle hesaplanan PR alanı adıyla sunulmaz.

Bir deney klasöründe:

- `model.json`: XGBoost modeli; pickle/joblib kullanılmaz.
- `schema.json`: sıralı özellik şeması ve model kimlikleri.
- `split_manifest.json`: örneklerin hangi bölüme ayrıldığı.
- `evaluation.json`: parametreler, kütüphane sürümleri, eşik, iterasyon aralığı ve ölçümler.
- `learning_curve.json`: doğrulama log loss geçmişi.

Skorlar kalibre edilmiş güven yüzdesi veya güvenlik garantisi sayılmaz. Model otomatik olarak frontend'e risk puanı göndermez. Tekrarlanan test sonuçlarına bakarak ayar değiştirmek test kümesini bağımsız olmaktan çıkarır; böyle bir durumda yeni bir son test kümesi gerekir.

## 6. Yapılan doğrulama ve sınırları

27 test yalnızca sentetik sayısal/JSON örneklerle geçti. Testler özellik sırası, eksik/bozuk vektörler, model kimliği, null-sıfır farkı, geçişli gruplama, yayıncı testinin korunması, sızıntı yakalama, onaysız etiketlerin reddi, metriklerin elle hesaplanan sonuçları ve komutların istem dışı eğitim başlatmaması üzerinde durur.

Hazırlama komutu sentetik JSONL ile uçtan uca çalıştırıldı. Eğitim çağrılarında test bölümünün kullanılmaması kontrollü bir XGBoost taklidiyle sınandı. **Gerçek XGBoost fit işlemi, gerçek veri ve uygulamanın canlı risk entegrasyonu bu aşamada test edilmedi.** Taklit test sonuçları proje doğruluğu olarak yorumlanmamalıdır.

```powershell
python -m unittest discover -s tests -p test_ml_pipeline.py -v
```

Teknik kaynaklar: [XGBoost native API ve model kaydı](https://xgboost.readthedocs.io/en/stable/python/python_api.html), [average precision tanımı](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html), [gruplu veri ayırma gerekçesi](https://scikit-learn.org/stable/modules/cross_validation.html).
