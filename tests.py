"""
=============================================================
  Tests for OrderBook and MatchingEngine
  Run with: python tests.py
=============================================================
"""

import sys
import traceback
from orderbook import OrderBook, Order
from matching_engine import MatchingEngine


# ─────────────────────────────────────────────
# TEST RUNNER HELPER
# ─────────────────────────────────────────────

passed = 0
failed = 0

def test(name: str, condition: bool, detail: str = ""):
    global passed, failed
    if condition:
        print(f"  ✅ PASS: {name}")
        passed += 1
    else:
        print(f"  ❌ FAIL: {name}" + (f" ({detail})" if detail else ""))
        failed += 1

def section(title: str):
    print(f"\n{'─'*52}")
    print(f"  {title}")
    print(f"{'─'*52}")


# ─────────────────────────────────────────────
# PART 1: ORDER BOOK TESTS
# ─────────────────────────────────────────────

section("TEST 1: ADD orders")
book = OrderBook("AAPL")

book.add("B001", "B", 100.0, 200)
book.add("B002", "B", 101.0, 100)
book.add("A001", "A", 102.0, 150)
book.add("A002", "A", 103.0, 300)

test("best_bid = 101.0",  book.best_bid() == 101.0)
test("best_ask = 102.0",  book.best_ask() == 102.0)
test("spread = 1.0",      book.spread() == 1.0)
test("mid = 101.5",       book.mid_price() == 101.5)
test("4 orders in book",  len(book.orders) == 4)
test("bid depth correct", book.bid_depth() == [(101.0, 100), (100.0, 200)])
test("ask depth correct", book.ask_depth() == [(102.0, 150), (103.0, 300)])


section("TEST 2: DELETE orders")
book.delete("B002")   # delete the best bid

test("best_bid drops to 100.0", book.best_bid() == 100.0)
test("3 orders remain",         len(book.orders) == 3)
test("B002 gone from orders",   "B002" not in book.orders)

# Deleting non-existent order should raise
try:
    book.delete("FAKE")
    test("delete non-existent raises", False, "should have raised KeyError")
except KeyError:
    test("delete non-existent raises", True)


section("TEST 3: EXECUTE orders (partial and full)")
book = OrderBook("MSFT")
book.add("B001", "B", 100.0, 200)
book.add("A001", "A", 102.0, 150)

# Partial execute
book.execute("B001", 50)
test("partial exec: qty reduces to 150", book.orders["B001"].quantity == 150)
test("partial exec: order still in book", "B001" in book.orders)

# Full execute
book.execute("A001", 150)
test("full exec: order removed from book", "A001" not in book.orders)
test("full exec: ask side empty",          book.best_ask() is None)

# Over-execute should raise
try:
    book.execute("B001", 9999)
    test("over-execute raises", False, "should have raised ValueError")
except ValueError:
    test("over-execute raises", True)


section("TEST 4: UPDATE orders")
book = OrderBook("GOOG")
book.add("B001", "B", 100.0, 200)
book.add("B002", "B", 99.0,  100)

# Update quantity only (keeps priority)
book.update("B001", new_quantity=150)
test("qty-only update: qty changes", book.orders["B001"].quantity == 150)
test("qty-only update: price same",  book.orders["B001"].price == 100.0)
test("best_bid still 100.0",         book.best_bid() == 100.0)

# Update price (loses priority, goes to new level)
book.update("B001", new_price=98.0)
test("price update: new price set",      book.orders["B001"].price == 98.0)
test("best_bid now 99.0 (B002 is top)", book.best_bid() == 99.0)
test("old price level 100 is gone",
     (100.0, 150) not in book.bid_depth())


section("TEST 5: Multiple orders at same price level (FIFO)")
book = OrderBook("TSLA")
book.add("B001", "B", 100.0, 100)
book.add("B002", "B", 100.0, 200)    # same price, arrives later
book.add("B003", "B", 100.0, 50)     # same price, arrives last

bids = book.bid_depth(1)
test("total qty at 100.0 = 350",  bids[0][1] == 350)

# B001 should be first in queue at this level (FIFO)
top_bid = book._bids.top_order()
test("FIFO: B001 is first at 100.0", top_bid.order_id == "B001")


section("TEST 6: Edge cases")
book = OrderBook("AMZN")
test("empty book: best_bid is None",  book.best_bid() is None)
test("empty book: best_ask is None",  book.best_ask() is None)
test("empty book: spread is None",    book.spread() is None)
test("empty book: mid is None",       book.mid_price() is None)

# Add and immediately delete
book.add("X001", "A", 50.0, 100)
book.delete("X001")
test("add then delete: book empty",   len(book.orders) == 0)
test("ask side empty after delete",   book.best_ask() is None)


# ─────────────────────────────────────────────
# PART 2: MATCHING ENGINE TESTS
# ─────────────────────────────────────────────

section("TEST 7: Matching Engine — exact fill")
print()
engine = MatchingEngine("BTC")

engine.add("A001", "A", 100.0, 50)   # SELL 50 @ $100
print("  → Adding BUY 50 @ $100 (should match):")
engine.add("B001", "B", 100.0, 50)   # BUY  50 @ $100 → should match!

test("trade executed",            len(engine.trade_history) == 1)
test("trade price = 100.0",       engine.trade_history[0].price == 100.0)
test("trade qty = 50",            engine.trade_history[0].quantity == 50)
test("both orders gone (exact fill)", len(engine.orders) == 0)
test("book empty after match",    engine.best_bid() is None and engine.best_ask() is None)


section("TEST 8: Matching Engine — partial fill")
print()
engine = MatchingEngine("ETH")

engine.add("A001", "A", 100.0, 200)   # SELL 200 @ $100
print("  → Adding BUY 50 @ $101 (aggressive, should partially fill):")
engine.add("B001", "B", 101.0, 50)    # BUY 50 → partially fills the sell

test("1 trade executed",           len(engine.trade_history) == 1)
test("trade qty = 50",             engine.trade_history[0].quantity == 50)
test("sell order still has 150",
     "A001" in engine.orders and engine.orders["A001"].quantity == 150)
test("buy order fully gone",       "B001" not in engine.orders)


section("TEST 9: Matching Engine — no match (spread exists)")
print()
engine = MatchingEngine("DOGE")

engine.add("A001", "A", 105.0, 100)
engine.add("B001", "B", 100.0, 100)   # bid < ask → no match

test("no trade (spread exists)",   len(engine.trade_history) == 0)
test("both orders in book",        len(engine.orders) == 2)
test("best_bid = 100.0",           engine.best_bid() == 100.0)
test("best_ask = 105.0",           engine.best_ask() == 105.0)


section("TEST 10: Matching Engine — cascade fills")
print()
engine = MatchingEngine("SPY")

# Build up sell side with multiple levels
engine.add("A001", "A", 100.0, 30)
engine.add("A002", "A", 101.0, 40)
engine.add("A003", "A", 102.0, 50)

# Large buy order that sweeps through multiple levels
print("  → Adding large BUY 80 @ $102 (sweeps 2 ask levels):")
engine.add("B001", "B", 102.0, 80)

# BUY 80 @ $102 sweeps:
#   30 from A001 @ $100  → A001 gone
#   40 from A002 @ $101  → A002 gone
#   10 from A003 @ $102  → A003 has 40 left
# So 3 trades, B001 fully consumed, A003 has 40 remaining
test("3 trades executed (swept 3 levels)", len(engine.trade_history) == 3)
test("A001 fully filled (30 shares)",      "A001" not in engine.orders)
test("A002 fully filled (40 shares)",      "A002" not in engine.orders)
test("A003 partially filled, 40 remain",
     "A003" in engine.orders and engine.orders["A003"].quantity == 40)
test("buy order B001 fully consumed",      "B001" not in engine.orders)


# ─────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────

print(f"\n{'═'*52}")
print(f"  TEST RESULTS")
print(f"{'═'*52}")
print(f"  Passed: {passed}")
print(f"  Failed: {failed}")
print(f"  Total:  {passed + failed}")
if failed == 0:
    print(f"\n  🏆 ALL TESTS PASSED! Ready for Algothon.")
else:
    print(f"\n  ⚠️  {failed} test(s) need fixing.")
print(f"{'═'*52}\n")