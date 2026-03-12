import matplotlib
matplotlib.use("Agg")  # non-interactive backend for saving; switch to TkAgg for display
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
import os


def _parse_timestamps(snapshots: list) -> list:
    return [datetime.fromisoformat(s["timestamp"]) for s in snapshots]


def plot_pnl(pnl_snapshots: list, show: bool = True, save_path: str = "pnl_chart.png") -> None:
    """Plot time-series P&L as a line chart."""
    if not pnl_snapshots:
        print("No P&L snapshots to plot.")
        return

    times = _parse_timestamps(pnl_snapshots)
    pnl_values = [s["pnl"] for s in pnl_snapshots]
    total_values = [s["total_value"] for s in pnl_snapshots]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    fig.suptitle("Stock Trader Sim — Performance", fontsize=14, fontweight="bold")

    # P&L subplot
    colors = ["green" if v >= 0 else "red" for v in pnl_values]
    ax1.axhline(0, color="gray", linewidth=0.8, linestyle="--")
    ax1.plot(times, pnl_values, color="steelblue", linewidth=1.5, marker="o", markersize=3)
    ax1.fill_between(times, pnl_values, 0,
                     where=[v >= 0 for v in pnl_values], alpha=0.2, color="green", label="Profit")
    ax1.fill_between(times, pnl_values, 0,
                     where=[v < 0 for v in pnl_values], alpha=0.2, color="red", label="Loss")
    ax1.set_ylabel("P&L (¥)")
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)

    # Total value subplot
    ax2.plot(times, total_values, color="darkorange", linewidth=1.5, marker="o", markersize=3)
    ax2.set_ylabel("Total Portfolio Value (¥)")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M"))
    plt.xticks(rotation=30, ha="right")
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=120, bbox_inches="tight")
    print(f"Chart saved: {os.path.abspath(save_path)}")

    if show:
        try:
            matplotlib.use("TkAgg")
            plt.show()
        except Exception:
            print("(Display not available — chart saved to file)")
    plt.close(fig)


def plot_positions(positions: dict, current_prices: dict, show: bool = True, save_path: str = "positions_chart.png") -> None:
    """Plot current position values as a pie chart."""
    if not positions:
        print("No positions to plot.")
        return

    labels = []
    values = []
    for symbol, pos in positions.items():
        price = current_prices.get(symbol, pos["avg_price"])
        val = pos["shares"] * price
        labels.append(symbol)
        values.append(val)

    fig, ax = plt.subplots(figsize=(7, 7))
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=140)
    ax.set_title("Current Positions by Value")
    plt.tight_layout()
    plt.savefig(save_path, dpi=120, bbox_inches="tight")
    print(f"Positions chart saved: {os.path.abspath(save_path)}")

    if show:
        try:
            matplotlib.use("TkAgg")
            plt.show()
        except Exception:
            print("(Display not available — chart saved to file)")
    plt.close(fig)
