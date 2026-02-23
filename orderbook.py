"""
=============================================================
  HRT-style Challenge: Order Book + Matching Engine
  Imperial College Algothon 2026
  NO EXTERNAL DEPENDENCIES - pure Python builtins only
=============================================================

CONCEPTS:
  - Order Book: live record of all outstanding buy/sell orders
  - Bid side: buyers, highest price first (best bid = top)
  - Ask side: sellers, lowest price first (best ask = top)
  - Spread: gap between best bid and best ask
  - Matching Engine: auto-executes trades when bid >= ask

DATA STRUCTURES:
  - self.orders: dict {order_id -> Order}       O(1) lookup by ID
  - PriceLevelBook wraps dict {price->deque} + sorted price list
    Uses bisect (binary search) for efficient sorted insertion
    FIFO within each price level (price-time priority)
=============================================================
"""

from collections import deque
from dataclasses import dataclass, field
from typing import Optional
import bisect
import time


@dataclass
class Order:
    order_id: str
    side: str           # 'B' = bid/buy, 'A' = ask/sell
    price: float
    quantity: int
    timestamp: float = field(default_factory=time.time)

    def __repr__(self):
        side_str = "BUY " if self.side == 'B' else "SELL"
        return f"Order({self.order_id} | {side_str} | ${self.price:.2f} x {self.quantity})"


@dataclass
class Trade:
    buy_order_id: str
    sell_order_id: str
    price: float
    quantity: int

    def __repr__(self):
        return (f"TRADE: {self.buy_order_id} bought {self.quantity} "
                f"from {self.sell_order_id} @ ${self.price:.2f}")


class PriceLevelBook:
    """Manages one side of the book: sorted price levels with FIFO queues."""
    def __init__(self, descending=False):
        self.levels: dict[float, deque] = {}
        self._sorted_prices: list[float] = []
        self.descending = descending

    def add_order(self, order: Order):
        p = order.price
        if p not in self.levels:
            self.levels[p] = deque()
            bisect.insort(self._sorted_prices, p)
        self.levels[p].append(order)

    def remove_order(self, order: Order):
        p = order.price
        if p in self.levels:
            self.levels[p].remove(order)
            if not self.levels[p]:
                del self.levels[p]
                idx = bisect.bisect_left(self._sorted_prices, p)
                if idx < len(self._sorted_prices) and self._sorted_prices[idx] == p:
                    self._sorted_prices.pop(idx)

    def best_price(self) -> Optional[float]:
        if not self._sorted_prices:
            return None
        return self._sorted_prices[-1] if self.descending else self._sorted_prices[0]

    def top_order(self) -> Optional[Order]:
        bp = self.best_price()
        if bp is None:
            return None
        q = self.levels[bp]
        return q[0] if q else None

    def depth(self, n=5) -> list:
        prices = list(reversed(self._sorted_prices)) if self.descending else self._sorted_prices[:]
        result = []
        for p in prices[:n]:
            qty = sum(o.quantity for o in self.levels[p])
            result.append((p, qty))
        return result

    def is_empty(self) -> bool:
        return len(self._sorted_prices) == 0


class OrderBook:
    def __init__(self, symbol: str = "UNKNOWN"):
        self.symbol = symbol
        self.orders: dict = {}
        self._bids = PriceLevelBook(descending=True)
        self._asks = PriceLevelBook(descending=False)
        self.add_count = self.delete_count = self.execute_count = self.update_count = 0

    def add(self, order_id: str, side: str, price: float, quantity: int) -> Order:
        if order_id in self.orders:
            raise ValueError(f"Order {order_id} already exists")
        if side not in ('B', 'A'):
            raise ValueError(f"Side must be 'B' or 'A', got '{side}'")
        if price <= 0:
            raise ValueError(f"Price must be positive, got {price}")
        if quantity <= 0:
            raise ValueError(f"Quantity must be positive, got {quantity}")
        order = Order(order_id=order_id, side=side, price=price, quantity=quantity)
        self.orders[order_id] = order
        self._add_to_book(order)
        self.add_count += 1
        return order

    def delete(self, order_id: str) -> Order:
        order = self._get_order(order_id)
        self._remove_from_book(order)
        del self.orders[order_id]
        self.delete_count += 1
        return order

    def execute(self, order_id: str, quantity: int) -> Order:
        order = self._get_order(order_id)
        if quantity > order.quantity:
            raise ValueError(f"Cannot execute {quantity} of {order_id} — only {order.quantity} remaining")
        order.quantity -= quantity
        self.execute_count += 1
        if order.quantity == 0:
            self._remove_from_book(order)
            del self.orders[order_id]
        return order

    def update(self, order_id: str, new_price=None, new_quantity=None) -> Order:
        order = self._get_order(order_id)
        if new_quantity is not None and new_quantity <= 0:
            raise ValueError("New quantity must be positive")
        if new_price is not None and new_price <= 0:
            raise ValueError("New price must be positive")
        price_changed = new_price is not None and new_price != order.price
        if price_changed:
            self._remove_from_book(order)
            order.price = new_price
            if new_quantity is not None:
                order.quantity = new_quantity
            order.timestamp = time.time()
            self._add_to_book(order)
        else:
            if new_quantity is not None:
                order.quantity = new_quantity
        self.update_count += 1
        return order

    def best_bid(self) -> Optional[float]:
        return self._bids.best_price()

    def best_ask(self) -> Optional[float]:
        return self._asks.best_price()

    def spread(self) -> Optional[float]:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return round(ba - bb, 6)

    def mid_price(self) -> Optional[float]:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return (bb + ba) / 2

    def bid_depth(self, levels=5):
        return self._bids.depth(levels)

    def ask_depth(self, levels=5):
        return self._asks.depth(levels)

    def _get_order(self, order_id: str) -> Order:
        if order_id not in self.orders:
            raise KeyError(f"Order {order_id} not found")
        return self.orders[order_id]

    def _add_to_book(self, order: Order):
        if order.side == 'B':
            self._bids.add_order(order)
        else:
            self._asks.add_order(order)

    def _remove_from_book(self, order: Order):
        if order.side == 'B':
            self._bids.remove_order(order)
        else:
            self._asks.remove_order(order)

    def display(self, levels=5):
        print(f"\n{'='*52}")
        print(f"  ORDER BOOK: {self.symbol}")
        print(f"{'='*52}")
        print(f"  {'PRICE':>10}  {'QTY':>8}  SIDE")
        print(f"  {'-'*35}")
        for price, qty in reversed(self.ask_depth(levels)):
            print(f"  {price:>10.2f}  {qty:>8}   ASK")
        print(f"  {'-'*35}")
        spread = self.spread()
        mid = self.mid_price()
        if spread is not None:
            print(f"  Spread: {spread:.2f}   Mid: {mid:.2f}")
        else:
            print(f"  (one side empty)")
        print(f"  {'-'*35}")
        for price, qty in self.bid_depth(levels):
            print(f"  {price:>10.2f}  {qty:>8}   BID")
        print(f"{'='*52}")
        print(f"  Orders: {len(self.orders)} | +{self.add_count} adds | -{self.delete_count} dels | x{self.execute_count} execs | ~{self.update_count} updates")
        print(f"{'='*52}\n")