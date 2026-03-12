import json
import os
from datetime import datetime
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()


class Portfolio:
    def __init__(self, initial_budget: float, portfolio_file: str = "portfolio.json"):
        self.portfolio_file = portfolio_file
        self.cash_balance: float = initial_budget
        self.initial_budget: float = initial_budget
        self.positions: dict = {}  # {symbol: {shares, avg_price}}
        self.trade_history: list = []
        self.pnl_snapshots: list = []  # [{timestamp, total_value, pnl}]

    @classmethod
    def load(cls, portfolio_file: str = "portfolio.json") -> "Portfolio":
        """Load portfolio state from JSON file."""
        with open(portfolio_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        p = cls.__new__(cls)
        p.portfolio_file = portfolio_file
        p.cash_balance = data["cash_balance"]
        p.initial_budget = data["initial_budget"]
        p.positions = data.get("positions", {})
        p.trade_history = data.get("trade_history", [])
        p.pnl_snapshots = data.get("pnl_snapshots", [])
        return p

    def save(self) -> None:
        """Persist portfolio state to JSON file."""
        data = {
            "cash_balance": self.cash_balance,
            "initial_budget": self.initial_budget,
            "positions": self.positions,
            "trade_history": self.trade_history,
            "pnl_snapshots": self.pnl_snapshots,
        }
        with open(self.portfolio_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def buy(self, symbol: str, shares: int, price: float, reasoning: str = "") -> bool:
        """Execute a buy order. Returns True on success."""
        from config import TRADING_UNIT
        shares = (shares // TRADING_UNIT) * TRADING_UNIT
        if shares <= 0:
            console.print(f"[yellow]BUY {symbol}: 1単元({TRADING_UNIT}株)未満のためスキップ[/yellow]")
            return False

        cost = shares * price
        if cost > self.cash_balance:
            console.print(f"[yellow]BUY {symbol}: insufficient cash (need ¥{cost:,.0f}, have ¥{self.cash_balance:,.0f})[/yellow]")
            return False

        self.cash_balance -= cost
        if symbol in self.positions:
            existing = self.positions[symbol]
            total_shares = existing["shares"] + shares
            total_cost = existing["shares"] * existing["avg_price"] + cost
            self.positions[symbol] = {
                "shares": total_shares,
                "avg_price": total_cost / total_shares,
            }
        else:
            self.positions[symbol] = {"shares": shares, "avg_price": price}

        trade = {
            "timestamp": datetime.now().isoformat(),
            "action": "BUY",
            "symbol": symbol,
            "shares": shares,
            "price": price,
            "total": cost,
            "reasoning": reasoning,
        }
        self.trade_history.append(trade)
        console.print(f"[green][BUY] {symbol} {shares}株 @ ¥{price:,.0f} = ¥{cost:,.0f}[/green]")
        return True

    def sell(self, symbol: str, shares: int, price: float, reasoning: str = "") -> bool:
        """Execute a sell order. Returns True on success."""
        if symbol not in self.positions:
            console.print(f"[yellow]SELL {symbol}: no position held[/yellow]")
            return False
        if shares <= 0:
            return False

        held = self.positions[symbol]["shares"]
        shares_to_sell = min(shares, held)
        proceeds = shares_to_sell * price
        self.cash_balance += proceeds

        if shares_to_sell >= held:
            del self.positions[symbol]
        else:
            self.positions[symbol]["shares"] -= shares_to_sell

        trade = {
            "timestamp": datetime.now().isoformat(),
            "action": "SELL",
            "symbol": symbol,
            "shares": shares_to_sell,
            "price": price,
            "total": proceeds,
            "reasoning": reasoning,
        }
        self.trade_history.append(trade)
        console.print(f"[red][SELL] {symbol} {shares_to_sell}株 @ ¥{price:,.0f} = ¥{proceeds:,.0f}[/red]")
        return True

    def get_positions_value(self, current_prices: dict) -> float:
        """Calculate total market value of all positions."""
        total = 0.0
        for symbol, pos in self.positions.items():
            price = current_prices.get(symbol, pos["avg_price"])
            total += pos["shares"] * price
        return total

    def get_pnl(self, current_prices: dict) -> dict:
        """Return P&L summary dict."""
        positions_value = self.get_positions_value(current_prices)
        total_value = self.cash_balance + positions_value
        pnl = total_value - self.initial_budget
        pnl_pct = pnl / self.initial_budget * 100
        return {
            "cash": self.cash_balance,
            "positions_value": positions_value,
            "total_value": total_value,
            "initial_budget": self.initial_budget,
            "pnl": pnl,
            "pnl_pct": pnl_pct,
        }

    def record_snapshot(self, current_prices: dict) -> None:
        """Save a P&L snapshot for charting."""
        pnl_data = self.get_pnl(current_prices)
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "total_value": pnl_data["total_value"],
            "pnl": pnl_data["pnl"],
            "pnl_pct": pnl_data["pnl_pct"],
            "cash": pnl_data["cash"],
        }
        self.pnl_snapshots.append(snapshot)

    def show_status(self, current_prices: dict) -> None:
        """Print rich-formatted portfolio status."""
        pnl = self.get_pnl(current_prices)

        console.rule("[bold cyan]Portfolio Status[/bold cyan]")

        # Summary table
        summary = Table(box=box.ROUNDED, show_header=False, title="Summary")
        summary.add_column("Item", style="bold")
        summary.add_column("Value", justify="right")
        summary.add_row("Initial Budget", f"¥{pnl['initial_budget']:,.0f}")
        summary.add_row("Cash Balance", f"¥{pnl['cash']:,.0f}")
        summary.add_row("Positions Value", f"¥{pnl['positions_value']:,.0f}")
        summary.add_row("Total Value", f"¥{pnl['total_value']:,.0f}")
        pnl_color = "green" if pnl["pnl"] >= 0 else "red"
        sign = "+" if pnl["pnl"] >= 0 else ""
        summary.add_row(
            "P&L",
            f"[{pnl_color}]{sign}¥{pnl['pnl']:,.0f} ({sign}{pnl['pnl_pct']:.2f}%)[/{pnl_color}]",
        )
        console.print(summary)

        # Positions table
        if self.positions:
            pos_table = Table(box=box.SIMPLE, title="Current Positions")
            pos_table.add_column("Symbol", style="cyan")
            pos_table.add_column("Shares", justify="right")
            pos_table.add_column("Avg Price", justify="right")
            pos_table.add_column("Current", justify="right")
            pos_table.add_column("Value", justify="right")
            pos_table.add_column("Unrealized P&L", justify="right")

            for symbol, pos in self.positions.items():
                cur_price = current_prices.get(symbol, pos["avg_price"])
                value = pos["shares"] * cur_price
                unrealized = (cur_price - pos["avg_price"]) * pos["shares"]
                u_color = "green" if unrealized >= 0 else "red"
                u_sign = "+" if unrealized >= 0 else ""
                pos_table.add_row(
                    symbol,
                    str(pos["shares"]),
                    f"¥{pos['avg_price']:,.0f}",
                    f"¥{cur_price:,.0f}",
                    f"¥{value:,.0f}",
                    f"[{u_color}]{u_sign}¥{unrealized:,.0f}[/{u_color}]",
                )
            console.print(pos_table)
        else:
            console.print("[dim]No open positions[/dim]")

        # Recent trades
        if self.trade_history:
            recent = self.trade_history[-10:]
            trade_table = Table(box=box.SIMPLE, title="Recent Trades (last 10)")
            trade_table.add_column("Time")
            trade_table.add_column("Action")
            trade_table.add_column("Symbol", style="cyan")
            trade_table.add_column("Shares", justify="right")
            trade_table.add_column("Price", justify="right")
            trade_table.add_column("Total", justify="right")
            trade_table.add_column("Reasoning")

            for t in reversed(recent):
                color = "green" if t["action"] == "BUY" else "red"
                trade_table.add_row(
                    t["timestamp"][:16].replace("T", " "),
                    f"[{color}]{t['action']}[/{color}]",
                    t["symbol"],
                    str(t["shares"]),
                    f"¥{t['price']:,.0f}",
                    f"¥{t['total']:,.0f}",
                    t.get("reasoning", ""),
                )
            console.print(trade_table)
