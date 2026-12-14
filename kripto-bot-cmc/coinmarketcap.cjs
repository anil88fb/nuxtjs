// CoinMarketCap bağdaştırıcısı — Kripto bot için
// Gerekli: Node 18+ (yerleşik fetch) ve .env içinde CMC_API_KEY
// Ücretsiz anahtar: https://pro.coinmarketcap.com (Basic plan: ayda 10.000 kredi)
//
// Kullanım:
//   const cmc = require('./coinmarketcap.cjs')   // ESM ise: import cmc from './coinmarketcap.cjs';
//   const piyasa = await cmc.piyasaDurumu();            // BTC dominansı, toplam piyasa değeri
//   const coin = await cmc.coinBilgileri(['ADA/USDT','XLM/USDT']);
//   if (!cmc.uygunMu(coin.ADA)) { /* bu coin'i atla */ }

const API = 'https://pro-api.coinmarketcap.com';
const ANAHTAR = process.env.CMC_API_KEY;
const ONBELLEK_MS = 15 * 60 * 1000; // 15 dk: kredi limitini aşmamak için

const onbellek = new Map(); // anahtar -> { zaman, veri }

async function istek(yol, parametreler = {}) {
  if (!ANAHTAR) throw new Error('CMC_API_KEY tanımlı değil (.env dosyasına ekleyin)');
  const url = new URL(API + yol);
  for (const [k, v] of Object.entries(parametreler)) url.searchParams.set(k, v);

  const anahtar = url.toString();
  const kayit = onbellek.get(anahtar);
  if (kayit && Date.now() - kayit.zaman < ONBELLEK_MS) return kayit.veri;

  const yanit = await fetch(url, {
    headers: { 'X-CMC_PRO_API_KEY': ANAHTAR, Accept: 'application/json' },
    signal: AbortSignal.timeout(15000),
  });
  const govde = await yanit.json().catch(() => ({}));
  if (!yanit.ok || (govde.status && govde.status.error_code)) {
    const mesaj = govde.status?.error_message || `HTTP ${yanit.status}`;
    // Hata olursa eski veriyi kullan, botu durdurma
    if (kayit) return kayit.veri;
    throw new Error('CoinMarketCap: ' + mesaj);
  }
  onbellek.set(anahtar, { zaman: Date.now(), veri: govde.data });
  return govde.data;
}

// 'ADA/USDT', 'ADA/USDT:USDT', 'ADAUSDT' -> 'ADA'
function sembolCoz(s) {
  return String(s).split(/[/:]/)[0].replace(/(USDT|BUSD|USDC)$/i, '').toUpperCase();
}

// Birden çok coin'i tek istekte çeker (1 kredi / 100 coin)
async function coinBilgileri(semboller) {
  const liste = [...new Set(semboller.map(sembolCoz))];
  if (!liste.length) return {};
  const veri = await istek('/v1/cryptocurrency/quotes/latest', { symbol: liste.join(','), convert: 'USD' });
  const sonuc = {};
  for (const sym of liste) {
    const c = veri[sym];
    if (!c) continue;
    const q = c.quote.USD;
    sonuc[sym] = {
      sembol: sym,
      ad: c.name,
      sira: c.cmc_rank,                 // piyasa değeri sıralaması
      fiyat: q.price,
      piyasaDegeri: q.market_cap,
      hacim24s: q.volume_24h,
      hacimDegisim24s: q.volume_change_24h,
      degisim1s: q.percent_change_1h,
      degisim24s: q.percent_change_24h,
      degisim7g: q.percent_change_7d,
      etiketler: c.tags || [],
    };
  }
  return sonuc;
}

// Genel piyasa: risk iştahını ölçmek için
async function piyasaDurumu() {
  const d = await istek('/v1/global-metrics/quotes/latest', { convert: 'USD' });
  const q = d.quote.USD;
  return {
    btcDominans: d.btc_dominance,
    btcDominansDegisim24s: d.btc_dominance_24h_percentage_change,
    toplamPiyasaDegeri: q.total_market_cap,
    toplamPiyasaDegisim24s: q.total_market_cap_yesterday_percentage_change,
    toplamHacim24s: q.total_volume_24h,
  };
}

// Basit filtre: küçük/likit olmayan coin'leri ele
function uygunMu(coin, { enKotuSira = 200, enAzHacim = 20_000_000 } = {}) {
  if (!coin) return false;
  return coin.sira <= enKotuSira && coin.hacim24s >= enAzHacim;
}

// Piyasa yönü: 'yukselis' | 'dusus' | 'notr'
function piyasaYonu(p) {
  if (p.toplamPiyasaDegisim24s > 2) return 'yukselis';
  if (p.toplamPiyasaDegisim24s < -2) return 'dusus';
  return 'notr';
}

module.exports = { coinBilgileri, piyasaDurumu, uygunMu, piyasaYonu, sembolCoz };
