# Signal Integrity Lab

[English README](README.en.md)

Signal Integrity Lab, bir darbenin titreşen bir zar üzerinde yayılmasını, sensör kayıtlarının doğrulanmasını ve modelin darbe yönünü tahmin etmesini tek bir deneyde birleştirir. Darbe konumunu değiştirebilir, sensör gürültüsü ekleyebilir, bir paketi tekrar gönderebilir ve karar eşiğini ayarlayabilirsin. 3B simülasyon, sensör grafikleri ve test sonuçları aynı veri akışını kullanır.

![3B dalga yüzeyi, sensör sinyalleri ve karar eşiği paneli](reports/demo.png)

## Yerelde çalıştır

Python 3.10 veya üzeri gerekir. Proje klasöründe şu komutları çalıştır.

```sh
python -m pip install -r requirements.txt
python -m signal_lab serve
```

Tarayıcıdan [127.0.0.1:8765](http://127.0.0.1:8765) adresini aç. Sunucu yalnızca yerel bilgisayardan gelen bağlantıları kabul eder. Tarayıcıda çevrimdışı açılabilen bir demo üretmek için `python -m signal_lab export` komutunu kullan. Bu sürüm, Python ile önceden hesaplanan deneyleri aynı kontrollerle yeniden oynatır.

## Sistem nasıl çalışıyor?

| Aşama | Uygulama |
| --- | --- |
| Simülasyon | Sönümlü dalga denklemi, 45 × 31 ızgarada açık sonlu farklar yöntemiyle çözülür. Kenarlar sabittir. Başlangıç yer değiştirmesi Gauss biçimindedir ve başlangıç hızı sıfırdır. İki sanal sensör yüzeyi sabit konumlardan ölçer. |
| Paket doğrulama | Sıra numarası, örnek sayısı ve büyük uçlu bayt sırasıyla kodlanan örnekler HMAC-SHA256 ile birlikte doğrulanır. Alıcı, doğrulama etiketini karşılaştırır ve tekrarlanan ya da daha eski sıra numaralarını reddeder. Her deneyde yeni bir ortak anahtar kullanılır. |
| Sınıflandırma | 4–8–1 yapısındaki sinir ağı, küçük veri gruplarıyla gradyan inişi ve NumPy ile uygulanan geri yayılım kullanılarak eğitilir. Model, seçilen simülasyon adımına kadar alınan doğrulanmış örnekleri kullanır. |
| Değerlendirme | Sinir ağı, iki sensör arasındaki enerji farkını kullanan bir kuralla karşılaştırılır. Karar eşiği değiştikçe modelin karar verdiği örneklerin oranı ve bu kararların hata oranı hesaplanır. |

## Test sonuçlarını yeniden üret

```sh
python -m unittest discover -s tests -v
python -m signal_lab benchmark
```

Eğitim kümesi 720 sentetik kayıttan oluşur. Farklı rastgelelik tohumlarıyla oluşturulan üç test grubunun her birinde 240 kayıt vardır. En zor grupta darbeler merkeze daha yakındır ve sensör gürültüsü daha yüksektir. Değerlendirmede gözlem süresi kayıttan kayda değişir. Tablo, %50 karar eşiğinde doğru sınıflandırılan kayıt sayısını gösterir.

| Test grubu | NumPy sinir ağı | Enerji kuralı |
| --- | ---: | ---: |
| Temiz | 240 / 240 | 240 / 240 |
| Gürültülü | 157 / 240 | 151 / 240 |
| Merkeze yakın, yüksek gürültü | 122 / 240 | 116 / 240 |

Eşik %80 olduğunda model, gürültülü grupta 101 kayıt için karar verir ve bunların 26’sında yanılır. En zor grupta karar verilen 85 kaydın 41’i hatalıdır. Bu fark, bir gürültü koşulunda belirlenen eşiğin başka koşullarda yeniden değerlendirilmesi gerektiğini gösterir. Model skoru kalibre edilmiş bir olasılık değildir. Sonuçlar simülasyonda kullanılan veri dağılımları için geçerlidir.

![Eğitim kaybı ve risk-kapsama eğrileri](reports/benchmark.png)

### Demo adımları

1. Sol veya sağ kenara darbe uygula ve dalgayı oynat. Zaman çizelgesini geri alarak modelin ilk adımlarda hangi ölçümlere sahip olduğunu gör.
2. Sensör gürültüsünü seç. Gürültü paket oluşturulmadan önce ölçüme karıştığı için alıcı gürültülü kaydı doğrulayabilir.
3. Paket içeriğinin değiştirildiği veya paketin tekrar gönderildiği senaryoyu seç. Alıcı, paketi sınıflandırma adımından önce reddeder.
4. Merkeze yakın ve yüksek gürültülü test grubuna geç. Eşiği değiştirerek karar sayısını ve hata oranını birlikte karşılaştır.

Demo, sıra numaralarını aynı süreçte çalışan bir alıcıda takip eder. Gerçek bir kurulumda akış kimliğini ve son sıra numarasını kalıcı olarak saklamak, anahtarları yönetmek ve modeli kullanılacağı fiziksel ekipmandan alınan kayıtlarla test etmek gerekir.
