"""
J.A.R.V.I.S. — Finance
Real-time stock prices, cryptocurrency prices, currency conversion, market summary.
All sources are FREE with no API keys required.

  Stocks      : Yahoo Finance v8 API (no key)
  Crypto      : CoinGecko public API (no key, 30 req/min free limit)
  Currency    : Frankfurter.app (completely free, ECB rates)
  Market data : Yahoo Finance indices

Usage:
  "What's Tesla at?"         → stock_price("TSLA")
  "Bitcoin price"            → crypto_price("bitcoin")
  "Convert 1000 USD to GBP" → convert_currency(1000, "USD", "GBP")
  "Market summary"           → market_summary()
"""

import requests

_TIMEOUT = 8
_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Jarvis/3.0"}

# ── Crypto name → CoinGecko ID ────────────────────────────────────────────────
_CRYPTO_IDS: dict = {
    "bitcoin": "bitcoin", "btc": "bitcoin",
    "ethereum": "ethereum", "eth": "ethereum",
    "solana": "solana", "sol": "solana",
    "cardano": "cardano", "ada": "cardano",
    "dogecoin": "dogecoin", "doge": "dogecoin",
    "xrp": "ripple", "ripple": "ripple",
    "polkadot": "polkadot", "dot": "polkadot",
    "avalanche": "avalanche-2", "avax": "avalanche-2",
    "chainlink": "chainlink", "link": "chainlink",
    "litecoin": "litecoin", "ltc": "litecoin",
    "shib": "shiba-inu", "shiba": "shiba-inu", "shiba inu": "shiba-inu",
    "bnb": "binancecoin", "binance": "binancecoin",
    "tether": "tether", "usdt": "tether",
    "usdc": "usd-coin", "usd coin": "usd-coin",
    "polygon": "matic-network", "matic": "matic-network",
    "near": "near", "near protocol": "near",
    "cosmos": "cosmos", "atom": "cosmos",
    "algorand": "algorand", "algo": "algorand",
    "stellar": "stellar", "xlm": "stellar",
    "monero": "monero", "xmr": "monero",
    "tron": "tron", "trx": "tron",
    "filecoin": "filecoin", "fil": "filecoin",
}

# ── Currency name → ISO code ──────────────────────────────────────────────────
_CURRENCY_CODES: dict = {
    "dollar": "USD", "dollars": "USD", "us dollar": "USD", "usd": "USD",
    "euro": "EUR", "euros": "EUR", "eur": "EUR",
    "pound": "GBP", "pounds": "GBP", "gbp": "GBP", "sterling": "GBP",
    "yen": "JPY", "jpy": "JPY",
    "rupee": "INR", "rupees": "INR", "inr": "INR",
    "canadian dollar": "CAD", "cad": "CAD",
    "australian dollar": "AUD", "aud": "AUD",
    "swiss franc": "CHF", "chf": "CHF",
    "yuan": "CNY", "rmb": "CNY", "renminbi": "CNY", "cny": "CNY",
    "dirham": "AED", "aed": "AED",
    "riyal": "SAR", "sar": "SAR",
    "won": "KRW", "krw": "KRW",
    "singapore dollar": "SGD", "sgd": "SGD",
    "hong kong dollar": "HKD", "hkd": "HKD",
    "ruble": "RUB", "rub": "RUB",
    "lira": "TRY", "try": "TRY",
    "real": "BRL", "brl": "BRL",
    "peso": "MXN", "mxn": "MXN",
    "zloty": "PLN", "pln": "PLN",
    "baht": "THB", "thb": "THB",
    "ringgit": "MYR", "myr": "MYR",
    "nok": "NOK", "sek": "SEK", "dkk": "DKK",
    "krona": "SEK", "krone": "DKK",
    "czech koruna": "CZK", "czk": "CZK",
    "hungarian forint": "HUF", "huf": "HUF",
    "philippine peso": "PHP", "php": "PHP",
    "indonesian rupiah": "IDR", "idr": "IDR",
    "new zealand dollar": "NZD", "nzd": "NZD",
    "israeli shekel": "ILS", "ils": "ILS",
    "south african rand": "ZAR", "zar": "ZAR",
}

_MARKET_INDICES: dict = {
    "^GSPC": "S&P 500",
    "^DJI":  "Dow Jones",
    "^IXIC": "NASDAQ",
    "^FTSE": "FTSE 100",
    "^GDAXI": "DAX",
    "^N225":  "Nikkei 225",
}


class Finance:

    @staticmethod
    def stock_price(symbol: str) -> str:
        """Get current stock price from Yahoo Finance — free, no key."""
        symbol = symbol.upper().strip().replace(" ", "")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1d"
        try:
            r = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
            r.raise_for_status()
            data   = r.json()
            result = data["chart"]["result"][0]
            meta   = result["meta"]

            price    = meta.get("regularMarketPrice") or meta.get("previousClose", 0)
            prev     = meta.get("previousClose", price)
            currency = meta.get("currency", "USD")
            name     = meta.get("longName") or meta.get("shortName") or symbol
            change   = price - prev
            pct      = (change / prev * 100) if prev else 0
            arrow    = "▲" if change >= 0 else "▼"

            return (
                f"{name} ({symbol}): {currency} {price:,.2f}  "
                f"{arrow} {abs(change):.2f} ({abs(pct):.2f}%) today, sir."
            )
        except (KeyError, IndexError):
            return (
                f"No data found for ticker '{symbol}'. "
                "Check the symbol is correct (e.g. AAPL, TSLA, MSFT), sir."
            )
        except requests.HTTPError as e:
            return f"Yahoo Finance returned an error for '{symbol}': {e}"
        except requests.RequestException as e:
            return f"Could not connect to stock data service: {e}"
        except Exception as e:
            return f"Stock lookup error: {e}"

    @staticmethod
    def crypto_price(symbol: str) -> str:
        """Get cryptocurrency price from CoinGecko — free, no key."""
        key     = symbol.lower().strip()
        coin_id = _CRYPTO_IDS.get(key, key.replace(" ", "-"))

        url = (
            "https://api.coingecko.com/api/v3/simple/price"
            f"?ids={coin_id}&vs_currencies=usd,gbp,eur&include_24hr_change=true"
            "&include_market_cap=true"
        )
        try:
            r = requests.get(url, timeout=_TIMEOUT)
            r.raise_for_status()
            data = r.json()

            if coin_id not in data:
                return (
                    f"No crypto data for '{symbol}'. "
                    "Try the full name (e.g. 'bitcoin', 'ethereum', 'solana'), sir."
                )

            info = data[coin_id]
            usd  = info.get("usd", 0)
            gbp  = info.get("gbp", 0)
            chg  = info.get("usd_24h_change", 0) or 0
            mcap = info.get("usd_market_cap", 0) or 0
            arrow = "▲" if chg >= 0 else "▼"

            mcap_str = ""
            if mcap >= 1_000_000_000:
                mcap_str = f" | Market cap: ${mcap / 1_000_000_000:.1f}B"

            fmt = f",.4f" if usd < 1 else f",.2f"
            return (
                f"{symbol.title()}: ${usd:{fmt}} USD / £{gbp:,.4f} GBP  "
                f"{arrow} {abs(chg):.2f}% (24h){mcap_str}, sir."
            )
        except Exception as e:
            return f"Crypto lookup failed: {e}"

    @staticmethod
    def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
        """Convert between currencies using Frankfurter.app (ECB rates, free)."""
        from_code = _CURRENCY_CODES.get(from_currency.lower().strip(), from_currency.upper()[:3])
        to_code   = _CURRENCY_CODES.get(to_currency.lower().strip(), to_currency.upper()[:3])

        url = f"https://api.frankfurter.app/latest?amount={amount}&from={from_code}&to={to_code}"
        try:
            r = requests.get(url, timeout=_TIMEOUT)
            if r.status_code == 422:
                return (
                    f"Unknown currency code '{from_code}' or '{to_code}', sir. "
                    "Please use standard codes like USD, GBP, EUR, INR."
                )
            r.raise_for_status()
            data   = r.json()
            result = data.get("rates", {}).get(to_code)
            if result is None:
                return f"Conversion from {from_code} to {to_code} not available, sir."

            rate = result / amount
            return (
                f"{amount:,.2f} {from_code} = {result:,.4f} {to_code}  "
                f"(rate: 1 {from_code} = {rate:.6f} {to_code}), sir."
            )
        except Exception as e:
            return f"Currency conversion failed: {e}"

    @staticmethod
    def market_summary() -> str:
        """Quick snapshot of major stock market indices."""
        lines = ["Global market snapshot:"]
        for symbol, name in _MARKET_INDICES.items():
            try:
                url = (
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
                    "?range=1d&interval=1d"
                )
                r    = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
                meta = r.json()["chart"]["result"][0]["meta"]
                price = meta.get("regularMarketPrice") or meta.get("previousClose", 0)
                prev  = meta.get("previousClose", price)
                pct   = ((price - prev) / prev * 100) if prev else 0
                arrow = "▲" if pct >= 0 else "▼"
                lines.append(f"  {name:<14}: {price:>10,.2f}  {arrow} {abs(pct):.2f}%")
            except Exception:
                lines.append(f"  {name:<14}: unavailable")
        return "\n".join(lines)
