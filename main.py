"""
Stock Trading Simulator with Claude AI
Usage:
  python main.py --init --budget 100000   # First-time setup + start loop
  python main.py                          # Resume from portfolio.json + start loop
  python main.py --status                 # Show P&L (no loop)
  python main.py --chart                  # Show/save P&L chart (no loop)
"""

import argparse
import os
import sys
import time
from datetime import datetime

import schedule
from rich.console import Console
from rich.panel import Panel

import config
from data_fetcher import fetch_history, compute_indicators, get_current_price
from portfolio import Portfolio
from analyzer import get_recommendation
from chart import plot_pnl, plot_positions

console = Console()


# ---------------------------------------------------------------------------
# Helper: collect current prices for all held + target symbols
# ---------------------------------------------------------------------------
def _collect_prices(symbols: list, positions: dict) -> dict:
    all_symbols = list(set(symbols) | set(positions.keys()))
    prices = {}
    for sym in all_symbols:
        try:
            prices[sym] = get_current_price(sym)
        except Exception as e:
            console.print(f"[dim]Price fetch failed for {sym}: {e}[/dim]")
    return prices


# ---------------------------------------------------------------------------
# Core trading cycle
# ---------------------------------------------------------------------------
def run_cycle(portfolio: Portfolio) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    console.rule(f"[bold cyan]Trading Cycle — {now}[/bold cyan]")

    current_prices = _collect_prices(config.DEFAULT_SYMBOLS, portfolio.positions)

    # Stop-loss check on existing positions (before asking Claude)
    for symbol, pos in list(portfolio.positions.items()):
        cur = current_prices.get(symbol)
        if cur is None:
            continue
        loss_pct = (cur - pos["avg_price"]) / pos["avg_price"]
        if loss_pct <= config.STOP_LOSS_PCT:
            console.print(
                f"[bold red]STOP-LOSS triggered for {symbol}: "
                f"{loss_pct*100:.2f}% — selling all {pos['shares']} shares[/bold red]"
            )
            portfolio.sell(symbol, pos["shares"], cur, "ストップロス発動")

    # Build portfolio state for Claude context
    total_value = portfolio.cash_balance + portfolio.get_positions_value(current_prices)
    portfolio_state = {
        "cash_balance": portfolio.cash_balance,
        "initial_budget": portfolio.initial_budget,
        "total_value": total_value,
        "positions": portfolio.positions,
    }

    # Analyze each target symbol
    for symbol in config.DEFAULT_SYMBOLS:
        try:
            console.print(f"\n[bold]{symbol}[/bold] — fetching data...")
            df = fetch_history(symbol, period="1mo", interval="1d")
            indicators = compute_indicators(df)
            cur_price = current_prices.get(symbol, indicators["current_price"])
            indicators["current_price"] = cur_price

            console.print(
                f"  RSI={indicators['rsi']:.1f}  MA5={indicators['ma5']:.2f}  "
                f"MA20={indicators['ma20']:.2f}  MACD={indicators['macd']:.4f}"
            )

            # Position concentration check
            pos_value = portfolio.positions.get(symbol, {}).get("shares", 0) * cur_price
            max_allowed = total_value * config.MAX_POSITION_PCT

            rec = get_recommendation(symbol, indicators, portfolio_state, cur_price)
            action = rec["action"]
            shares = rec["shares"]
            reasoning = rec["reasoning"]

            console.print(f"  Claude: [{action}] {shares}株 — {reasoning}")

            if action == "BUY" and shares > 0:
                # Clamp to concentration limit
                current_pos_val = pos_value
                buy_value = shares * cur_price
                if current_pos_val + buy_value > max_allowed:
                    allowed_shares = max(0, int((max_allowed - current_pos_val) / cur_price) // config.TRADING_UNIT * config.TRADING_UNIT)
                    if allowed_shares == 0:
                        console.print(f"  [yellow]Position limit reached for {symbol}, skipping BUY[/yellow]")
                        continue
                    console.print(f"  [yellow]Clamping shares from {shares} to {allowed_shares} (30% limit)[/yellow]")
                    shares = allowed_shares
                # Cash check
                if portfolio.cash_balance < portfolio.initial_budget * config.MIN_CASH_PCT:
                    console.print(f"  [yellow]Cash below 20% of budget, skipping BUY[/yellow]")
                    continue
                portfolio.buy(symbol, shares, cur_price, reasoning)

            elif action == "SELL" and shares > 0:
                portfolio.sell(symbol, shares, cur_price, reasoning)

            else:
                console.print(f"  [dim][HOLD] {symbol} — no trade[/dim]")

        except Exception as e:
            console.print(f"[red]Error processing {symbol}: {e}[/red]")

    # Refresh prices after trades, record snapshot
    current_prices = _collect_prices(config.DEFAULT_SYMBOLS, portfolio.positions)
    portfolio.record_snapshot(current_prices)
    portfolio.save()

    # Print P&L summary
    pnl = portfolio.get_pnl(current_prices)
    color = "green" if pnl["pnl"] >= 0 else "red"
    sign = "+" if pnl["pnl"] >= 0 else ""
    console.print(
        Panel(
            f"Cash: ¥{pnl['cash']:,.0f}  |  Positions: ¥{pnl['positions_value']:,.0f}  |  "
            f"Total: ¥{pnl['total_value']:,.0f}  |  "
            f"P&L: [{color}]{sign}¥{pnl['pnl']:,.0f} ({sign}{pnl['pnl_pct']:.2f}%)[/{color}]",
            title="P&L Summary",
            border_style="cyan",
        )
    )

    # Update chart silently (no display, just save)
    try:
        plot_pnl(portfolio.pnl_snapshots, show=False, save_path="pnl_chart.png")
    except Exception as e:
        console.print(f"[dim]Chart update failed: {e}[/dim]")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Stock Trading Simulator with Claude AI")
    parser.add_argument("--init", action="store_true", help="Initialize a new portfolio")
    parser.add_argument("--budget", type=float, default=config.DEFAULT_BUDGET,
                        help="Initial budget in JPY (used with --init)")
    parser.add_argument("--status", action="store_true", help="Show P&L status and exit")
    parser.add_argument("--chart", action="store_true", help="Show P&L chart and exit")
    args = parser.parse_args()

    pf_file = config.PORTFOLIO_FILE

    # --status
    if args.status:
        if not os.path.exists(pf_file):
            console.print("[red]portfolio.json not found. Run with --init first.[/red]")
            sys.exit(1)
        portfolio = Portfolio.load(pf_file)
        prices = _collect_prices(config.DEFAULT_SYMBOLS, portfolio.positions)
        portfolio.show_status(prices)
        sys.exit(0)

    # --chart
    if args.chart:
        if not os.path.exists(pf_file):
            console.print("[red]portfolio.json not found. Run with --init first.[/red]")
            sys.exit(1)
        portfolio = Portfolio.load(pf_file)
        prices = _collect_prices(config.DEFAULT_SYMBOLS, portfolio.positions)
        plot_pnl(portfolio.pnl_snapshots, show=True, save_path="pnl_chart.png")
        plot_positions(portfolio.positions, prices, show=True, save_path="positions_chart.png")
        sys.exit(0)

    # --init
    if args.init:
        if os.path.exists(pf_file):
            console.print(f"[yellow]portfolio.json already exists.[/yellow]")
            answer = console.input("Overwrite and reset? [y/N]: ").strip().lower()
            if answer != "y":
                console.print("Aborted.")
                sys.exit(0)
        portfolio = Portfolio(initial_budget=args.budget, portfolio_file=pf_file)
        portfolio.save()
        console.print(
            Panel(
                f"Portfolio initialized with ¥{args.budget:,.0f}",
                title="[green]Init complete[/green]",
                border_style="green",
            )
        )
    else:
        # Resume mode
        if not os.path.exists(pf_file):
            console.print(
                "[red]portfolio.json not found. Run with --init --budget <amount> first.[/red]"
            )
            sys.exit(1)
        portfolio = Portfolio.load(pf_file)
        console.print(
            Panel(
                f"Resumed portfolio. Cash: ¥{portfolio.cash_balance:,.0f}  "
                f"Positions: {list(portfolio.positions.keys())}",
                title="[cyan]Portfolio Loaded[/cyan]",
                border_style="cyan",
            )
        )

    # Validate API key
    if not config.ANTHROPIC_API_KEY:
        console.print("[red]ANTHROPIC_API_KEY not set. Create a .env file with your key.[/red]")
        sys.exit(1)

    console.print("[bold cyan]Starting 1-hour trading loop. Press Ctrl+C to stop.[/bold cyan]")

    # Run immediately on start, then every hour
    run_cycle(portfolio)

    schedule.every(1).hours.do(run_cycle, portfolio=portfolio)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        console.print("\n[yellow]Loop stopped by user.[/yellow]")
        prices = _collect_prices(config.DEFAULT_SYMBOLS, portfolio.positions)
        portfolio.show_status(prices)


if __name__ == "__main__":
    main()
