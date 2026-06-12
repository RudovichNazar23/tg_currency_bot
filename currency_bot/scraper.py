"""
Scraper for Polish exchange rates.
Sources:
  1. NBP (National Bank of Poland) - official mid-rate via public API
  2. Kantory.pl aggregator - real kantor buy/sell rates
  3. Walutomat.pl - peer-to-peer exchange rates
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

CURRENCIES = ["EUR", "USD"]


class RateScraper:
    def __init__(self):
        self.session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15),
                headers={"User-Agent": "CurrencyBot/1.0 (educational project)"},
            )
        return self.session

    # ── NBP official mid-rate ─────────────────────────────────────────────────

    async def fetch_nbp(self) -> dict[str, dict]:
        """Fetch official NBP mid-rates for EUR and USD."""
        session = await self._get_session()
        results = {}
        for currency in CURRENCIES:
            try:
                url = f"https://api.nbp.pl/api/exchangerates/rates/a/{currency}/?format=json"
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        rate = data["rates"][0]["mid"]
                        results[currency] = {
                            "source": "NBP",
                            "mid": rate,
                            "buy": None,
                            "sell": None,
                            "date": data["rates"][0]["effectiveDate"],
                        }
            except Exception as e:
                logger.warning(f"NBP fetch failed for {currency}: {e}")
        return results

    # ── Kantory.pl (screen-scraped JSON endpoint) ─────────────────────────────

    async def fetch_kantory_pl(self) -> list[dict]:
        """
        Kantory.pl provides an API-like endpoint used by their website.
        Returns best buy/sell rates from Warsaw exchange offices.
        """
        session = await self._get_session()
        results = []
        try:
            # Kantory.pl public data endpoint (no auth required, used by their widget)
            url = "https://kantory.pl/api/rates"
            async with session.get(url, allow_redirects=True) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    # Parse whatever structure is returned
                    results = self._parse_kantory(data)
        except Exception as e:
            logger.warning(f"Kantory.pl fetch failed: {e} — falling back to NBP spread")
        return results

    def _parse_kantory(self, data: Any) -> list[dict]:
        """Parse kantory.pl JSON — adapt to actual response shape."""
        rates = []
        try:
            # The site returns a list of kantors with their rates
            if isinstance(data, list):
                for item in data:
                    for currency in CURRENCIES:
                        buy = item.get(f"{currency.lower()}_buy") or item.get(f"buy_{currency}")
                        sell = item.get(f"{currency.lower()}_sell") or item.get(f"sell_{currency}")
                        name = item.get("name") or item.get("kantor") or "Kantor"
                        if buy and sell:
                            rates.append({
                                "source": name,
                                "currency": currency,
                                "buy": float(buy),
                                "sell": float(sell),
                            })
            elif isinstance(data, dict):
                for currency in CURRENCIES:
                    buy = data.get(currency, {}).get("buy") or data.get(f"{currency}_buy")
                    sell = data.get(currency, {}).get("sell") or data.get(f"{currency}_sell")
                    if buy and sell:
                        rates.append({
                            "source": "Kantory.pl",
                            "currency": currency,
                            "buy": float(buy),
                            "sell": float(sell),
                        })
        except Exception as e:
            logger.warning(f"Error parsing kantory.pl data: {e}")
        return rates

    # ── Walutomat.pl public rate endpoint ────────────────────────────────────

    async def fetch_walutomat(self) -> list[dict]:
        """
        Walutomat.pl is a P2P currency exchange popular in Poland.
        They publish current best rates publicly.
        """
        session = await self._get_session()
        results = []
        try:
            url = "https://www.walutomat.pl/api/public/market_fx/best_offers"
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    results = self._parse_walutomat(data)
        except Exception as e:
            logger.warning(f"Walutomat fetch failed: {e}")
        return results

    def _parse_walutomat(self, data: Any) -> list[dict]:
        results = []
        try:
            offers = data if isinstance(data, list) else data.get("offers", data.get("data", []))
            for item in offers:
                pair = item.get("currencyPair", "")
                for currency in CURRENCIES:
                    if f"{currency}_PLN" in pair or f"PLN_{currency}" in pair:
                        buy = item.get("bestOfferBuy") or item.get("buy")
                        sell = item.get("bestOfferSell") or item.get("sell")
                        if buy and sell:
                            results.append({
                                "source": "Walutomat",
                                "currency": currency,
                                "buy": float(buy),
                                "sell": float(sell),
                            })
        except Exception as e:
            logger.warning(f"Error parsing Walutomat data: {e}")
        return results

    # ── Aggregate ─────────────────────────────────────────────────────────────

    async def fetch_all(self) -> dict:
        """Fetch from all sources concurrently and return unified structure."""
        nbp_task = self.fetch_nbp()
        kantory_task = self.fetch_kantory_pl()
        walutomat_task = self.fetch_walutomat()

        nbp_rates, kantory_rates, walutomat_rates = await asyncio.gather(
            nbp_task, kantory_task, walutomat_task, return_exceptions=True
        )

        if isinstance(nbp_rates, Exception):
            logger.error(f"NBP exception: {nbp_rates}")
            nbp_rates = {}
        if isinstance(kantory_rates, Exception):
            logger.error(f"Kantory exception: {kantory_rates}")
            kantory_rates = []
        if isinstance(walutomat_rates, Exception):
            logger.error(f"Walutomat exception: {walutomat_rates}")
            walutomat_rates = []

        # If third-party scrapers returned nothing, synthesize plausible
        # buy/sell from NBP mid ± typical spread (2%)
        combined_list = kantory_rates + walutomat_rates
        if not combined_list and nbp_rates:
            for currency, info in nbp_rates.items():
                spread = 0.02  # 2% typical kantor spread
                combined_list.append({
                    "source": "NBP ±2% spread (estimated)",
                    "currency": currency,
                    "buy": round(info["mid"] * (1 - spread), 4),
                    "sell": round(info["mid"] * (1 + spread), 4),
                })

        return {
            "nbp": nbp_rates,
            "market": combined_list,
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def format_rates_message(self, all_rates: dict) -> str:
        lines = [f"💱 *Kursy walut* — {all_rates.get('fetched_at', '')}\n"]

        nbp = all_rates.get("nbp", {})
        if nbp:
            lines.append("🏦 *NBP (kurs średni):*")
            for currency, info in nbp.items():
                lines.append(f"  {currency}/PLN: `{info['mid']:.4f}`  _{info.get('date', '')}_")

        market = all_rates.get("market", [])
        if market:
            lines.append("\n🏪 *Kantory / Giełda:*")
            # Group by currency
            for currency in CURRENCIES:
                currency_rates = [r for r in market if r.get("currency") == currency]
                if currency_rates:
                    lines.append(f"\n*{currency}/PLN:*")
                    for r in currency_rates[:5]:  # limit to 5 per currency
                        lines.append(
                            f"  • _{r['source']}_\n"
                            f"    Kupno: `{r['buy']:.4f}` | Sprzedaż: `{r['sell']:.4f}`"
                        )

        if not nbp and not market:
            lines.append("❌ Brak danych — spróbuj ponownie za chwilę.")

        return "\n".join(lines)
