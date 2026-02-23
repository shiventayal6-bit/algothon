"""
=============================================================
  Matching Engine — extends OrderBook
  Auto-matches trades when best_bid >= best_ask
=============================================================
"""

from orderbook import OrderBook, Order, Trade
from typing import Optional


class MatchingEngine(OrderBook):
    def __init__(self, symbol: str = "UNKNOWN"):
        super().__init__(symbol)
        self.trade_history = []

    def add(self, order_id, side, price, quantity):
        order = super().add(order_id, side, price, quantity)
        self._match()
        return order

    def update(self, order_id, new_price=None, new_quantity=None):
        order = super().update(order_id, new_price, new_quantity)
        self._match()
        return order

    def _match(self):
        """Keep matching while best_bid >= best_ask."""
        while True:
            bb = self.best_bid()
            ba = self.best_ask()
            if bb is None or ba is None or bb < ba:
                break

            top_bid = self._bids.top_order()
            top_ask = self._asks.top_order()

            trade_qty   = min(top_bid.quantity, top_ask.quantity)
            trade_price = ba   # resting ask price

            trade = Trade(
                buy_order_id=top_bid.order_id,
                sell_order_id=top_ask.order_id,
                price=trade_price,
                quantity=trade_qty
            )
            self.trade_history.append(trade)
            print(f"  >> {trade}")

            bid_id = top_bid.order_id
            ask_id = top_ask.order_id
            self.execute(bid_id, trade_qty)
            if ask_id in self.orders:
                self.execute(ask_id, trade_qty)

    def display_trades(self):
        print(f"\n{'='*52}")
        print(f"  TRADE HISTORY: {self.symbol} ({len(self.trade_history)} trades)")
        print(f"{'='*52}")
        if not self.trade_history:
            print("  No trades yet.")
        for i, t in enumerate(self.trade_history, 1):
            print(f"  [{i:3}] {t}")
        if self.trade_history:
            vol  = sum(t.quantity for t in self.trade_history)
            vwap = sum(t.price * t.quantity for t in self.trade_history) / vol
            print(f"\n  Total volume: {vol}")
            print(f"  VWAP: ${vwap:.4f}")
        print(f"{'='*52}\n")