import json
import re
import anthropic
from rich.console import Console
from rich.panel import Panel
import config

console = Console()


def get_recommendation(
    symbol: str,
    indicators: dict,
    portfolio_state: dict,
    current_price: float,
) -> dict:
    """
    Call Claude API to get a trading recommendation.

    Returns:
        {
            "action": "BUY" | "SELL" | "HOLD",
            "shares": int,
            "reasoning": str
        }
    """
    # Build context string
    ind_str = "\n".join(f"  {k}: {v}" for k, v in indicators.items())
    pos = portfolio_state.get("positions", {}).get(symbol, {})
    pos_str = (
        f"  Held: {pos['shares']} shares @ avg ¥{pos['avg_price']:,.0f}"
        if pos
        else "  No position"
    )
    cash = portfolio_state.get("cash_balance", 0)
    initial = portfolio_state.get("initial_budget", 1)
    total_value = portfolio_state.get("total_value", cash)
    cash_pct = cash / initial * 100

    prompt = f"""You are a quantitative stock trading assistant for a paper trading simulation.
Analyze the following stock and provide a trading recommendation.

## Stock: {symbol}
## Current Price: ¥{current_price:,.0f}

## Technical Indicators:
{ind_str}

## Current Portfolio State:
{pos_str}
  Cash Balance: ¥{cash:,.0f} ({cash_pct:.1f}% of initial budget)
  Total Portfolio Value: ¥{total_value:,.0f}
  Initial Budget: ¥{initial:,.0f}

## Trading Rules (MUST follow):
1. Never allocate more than 30% of total portfolio value to a single stock
2. Recommend SELL if unrealized loss on position exceeds 5% (stop-loss)
3. Do NOT recommend BUY if cash < 20% of initial budget (¥{initial * 0.20:,.0f})
4. Trade in multiples of 100 shares (trading unit). Never recommend fractional units.
5. Base decisions on technical signals: RSI overbought >70 / oversold <30, MACD crossover, MA crossover

## Response Format (JSON only, no extra text):
{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": <integer, 0 if HOLD>,
  "reasoning": "<1-2文の日本語による説明>"
}}

Respond with ONLY the JSON object."""

    console.print(Panel(prompt, title=f"[bold blue]Prompt — {symbol}[/bold blue]", border_style="dim"))

    if config.LLM_PROVIDER == "azure":
        from openai import AzureOpenAI
        client = AzureOpenAI(
            azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
            api_key=config.AZURE_OPENAI_API_KEY,
            api_version=config.AZURE_OPENAI_API_VERSION,
        )
        response = client.chat.completions.create(
            model=config.AZURE_OPENAI_DEPLOYMENT,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.choices[0].message.content.strip()
    else:
        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        message = client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    # Extract JSON object (handles preamble text from LLM)
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    json_str = m.group() if m else raw

    try:
        rec = json.loads(json_str)
    except json.JSONDecodeError:
        # Retry after collapsing literal newlines inside string values
        try:
            rec = json.loads(re.sub(r"\n", " ", json_str))
        except json.JSONDecodeError:
            rec = {"action": "HOLD", "shares": 0, "reasoning": f"Parse error: {raw}"}

    # Validate and sanitize
    rec["action"] = rec.get("action", "HOLD").upper()
    if rec["action"] not in ("BUY", "SELL", "HOLD"):
        rec["action"] = "HOLD"
    rec["shares"] = max(0, int(rec.get("shares", 0)))
    rec["reasoning"] = rec.get("reasoning", "")

    return rec
