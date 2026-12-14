# CoinMarketCap bağdaştırıcısı: kurulum

## 1. API anahtarı al
- https://pro.coinmarketcap.com adresinden ücretsiz hesap aç (Basic plan, ayda 10.000 kredi).
- Bot klasöründeki `.env` dosyasına şu satırı ekle:
  `CMC_API_KEY=anahtarın_buraya`

## 2. Dosyayı koy
`coinmarketcap.cjs` dosyasını `Masaüstü\KRIPTO BOT` klasörüne kopyala.

## 3. Botu bağla
Evdeki bilgisayarda Claude Code'u `KRIPTO BOT` klasöründe aç ve şunu yapıştır:

> Klasöre `coinmarketcap.cjs` adında bir CoinMarketCap bağdaştırıcısı ekledim. Bunu bota bağla:
> 1. Coin taramasında aday coinleri `coinBilgileri()` ile tek istekte çek, `uygunMu()` filtresinden geçmeyenleri ele (ilk 200 sıra, en az 20 milyon $ hacim).
> 2. Her döngüde `piyasaDurumu()` çağır. `piyasaYonu()` 'dusus' derse yeni LONG açma, 'yukselis' derse yeni SHORT açma.
> 3. CMC verisini log'a ve Telegram bildirimine bir satır olarak ekle (BTC dominansı, toplam piyasa 24s değişimi).
> 4. CMC hata verirse bot durmasın: uyarıyı log'a yaz ve CMC filtresi olmadan devam et.
> 5. Bot çalışırken değişiklik yapma; önce durdur, test et, sonra yeniden başlat.

## Kredi kullanımı
Modül her isteğin sonucunu 15 dakika saklar. Bot 5 dakikada bir dönse bile bu iki çağrı günde yaklaşık 200 kredi harcar. Bu, ücretsiz planın günlük payının (~330) altında kalır.
