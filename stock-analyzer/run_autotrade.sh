#!/usr/bin/env bash
# Daily auto-trade. Edit the settings, then schedule it (see IBKR.md).
# Start with PORT=4002 (paper) and keep --execute off until you trust the dry runs.
cd "$(dirname "$0")"
PORT=4002            # IB Gateway: paper 4002, live 4001
MAX_CAPITAL=10000    # most US dollars the strategy may manage
PROFILE=balanced     # balanced or growth
REGION=eu            # eu: UCITS funds in London; us: US-listed funds
EXTRA=""             # add: --execute   (and --live for a real-money account)
mkdir -p "$HOME/.stockanalyzer"
python3 -m stockanalyzer.autotrade --port "$PORT" --max-capital "$MAX_CAPITAL" --profile "$PROFILE" --region "$REGION" $EXTRA >> "$HOME/.stockanalyzer/run.log" 2>&1
