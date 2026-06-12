"""
Alert Engine — compares live rates against user-defined thresholds.

Threshold semantics:
  buy_eur / buy_usd  → alert when a kantor SELLS the currency (you BUY) at or
                        below your threshold  (cheap EUR/USD for you)
  sell_eur / sell_usd → alert when a kantor BUYS the currency (you SELL) at or
                        above your threshold  (good rate for selling your EUR/USD)
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Default "reasonable" thresholds used when user hasn't set custom ones.
# Update these to match current market conditions.
DEFAULT_THRESHOLDS = {
    "buy_eur":  4.22,   # alert if you can buy EUR cheaper than this
    "buy_usd":  3.90,   # alert if you can buy USD cheaper than this
    "sell_eur": 4.28,   # alert if you can sell EUR for more than this
    "sell_usd": 3.95,   # alert if you can sell USD for more than this
}


class AlertEngine:
    def evaluate(self, all_rates: dict, user_prefs: dict) -> list[str]:
        """
        Returns a list of alert message strings for this user.
        Empty list means no alert conditions met.
        """
        market: list[dict] = all_rates.get("market", [])
        nbp: dict = all_rates.get("nbp", {})
        alerts = []

        for currency in ("EUR", "USD"):
            currency_rates = [r for r in market if r.get("currency") == currency]
            if not currency_rates:
                continue

            # ── Buy alerts (you want to buy EUR/USD cheap) ───────────────────
            buy_key = f"buy_{currency.lower()}"
            threshold_buy = user_prefs.get(buy_key) or DEFAULT_THRESHOLDS.get(buy_key)
            if threshold_buy:
                best_sell_rate = min(currency_rates, key=lambda r: r["sell"])
                if best_sell_rate["sell"] <= threshold_buy:
                    diff = threshold_buy - best_sell_rate["sell"]
                    pct = (diff / threshold_buy) * 100
                    nbp_mid = nbp.get(currency, {}).get("mid")
                    nbp_line = f"\n  NBP mid: `{nbp_mid:.4f}`" if nbp_mid else ""
                    alerts.append(
                        f"🟢 *Okazja — tanie {currency}!*\n\n"
                        f"  Kantor: _{best_sell_rate['source']}_\n"
                        f"  Cena kupna {currency}: *{best_sell_rate['sell']:.4f} PLN*\n"
                        f"  Twój próg: `{threshold_buy:.4f}` PLN\n"
                        f"  Oszczędność: *{diff:.4f} PLN ({pct:.1f}%)*{nbp_line}\n\n"
                        f"💡 To dobry moment żeby kupić {currency}!"
                    )

            # ── Sell alerts (you want to sell EUR/USD at a high price) ────────
            sell_key = f"sell_{currency.lower()}"
            threshold_sell = user_prefs.get(sell_key) or DEFAULT_THRESHOLDS.get(sell_key)
            if threshold_sell:
                best_buy_rate = max(currency_rates, key=lambda r: r["buy"])
                if best_buy_rate["buy"] >= threshold_sell:
                    diff = best_buy_rate["buy"] - threshold_sell
                    pct = (diff / threshold_sell) * 100
                    nbp_mid = nbp.get(currency, {}).get("mid")
                    nbp_line = f"\n  NBP mid: `{nbp_mid:.4f}`" if nbp_mid else ""
                    alerts.append(
                        f"💰 *Wysoki kurs skupu {currency}!*\n\n"
                        f"  Kantor: _{best_buy_rate['source']}_\n"
                        f"  Cena skupu {currency}: *{best_buy_rate['buy']:.4f} PLN*\n"
                        f"  Twój próg: `{threshold_sell:.4f}` PLN\n"
                        f"  Premia: *+{diff:.4f} PLN (+{pct:.1f}%)*{nbp_line}\n\n"
                        f"💡 To dobry moment żeby sprzedać {currency}!"
                    )

        return alerts
