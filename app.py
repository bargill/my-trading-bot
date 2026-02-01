import streamlit as st
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.common.exceptions import APIError
import pandas as pd

# --- CONFIGURATION (Load from Streamlit Secrets) ---
# We will set these up in the deployment step.
try:
    API_KEY = st.secrets["ALPACA_KEY"]
    SECRET_KEY = st.secrets["ALPACA_SECRET"]
    PAPER = True
except FileNotFoundError:
    st.error("⚠️ API Keys not found! Please set them in Streamlit Secrets.")
    st.stop()

# Initialize Client
client = TradingClient(API_KEY, SECRET_KEY, paper=PAPER)

# --- TRADING FUNCTIONS ---

def get_account_data():
    """Fetches cash and buying power."""
    try:
        account = client.get_account()
        return float(account.cash), float(account.buying_power), float(account.portfolio_value)
    except APIError as e:
        st.error(f"Alpaca Error: {e}")
        return 0, 0, 0

def get_positions():
    """Fetches currently held stocks."""
    try:
        positions = client.get_all_positions()
        data = []
        for p in positions:
            data.append({
                "Symbol": p.symbol,
                "Qty": float(p.qty),
                "Value": float(p.market_value),
                "P/L ($)": float(p.unrealized_pl),
                "P/L (%)": float(p.unrealized_plpc) * 100
            })
        return pd.DataFrame(data)
    except APIError:
        return pd.DataFrame()

def place_trade(symbol, qty, side):
    """Executes a Buy or Sell order."""
    try:
        side_enum = OrderSide.BUY if side == "Buy" else OrderSide.SELL
        
        # MARKET ORDER
        order_data = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=side_enum,
            time_in_force=TimeInForce.DAY
        )
        
        client.submit_order(order_data=order_data)
        return True, f"Order submitted to {side} {qty} shares of {symbol}."
    except APIError as e:
        return False, str(e)

# --- STREAMLIT UI LAYOUT ---

st.set_page_config(page_title="My Algo Trader", layout="wide")
st.title("⚡ Personal Trading Dashboard")

# 1. SIDEBAR: Account Info
cash, power, port_value = get_account_data()
st.sidebar.header("💼 Account Overview")
st.sidebar.metric("Portfolio Value", f"${port_value:,.2f}")
st.sidebar.metric("Settled Cash", f"${cash:,.2f}")
st.sidebar.metric("Buying Power", f"${power:,.2f}", delta_color="normal")
if power < cash:
    st.sidebar.warning("⚠️ Pending Settlement (T+1)")

# 2. MAIN SECTION: Trading Control
st.subheader("🛠️ Execute Trade")

col1, col2, col3 = st.columns(3)
with col1:
    symbol = st.text_input("Stock Symbol", value="AAPL").upper()
with col2:
    action = st.selectbox("Action", ["Buy", "Sell"])
with col3:
    qty = st.number_input("Quantity (Shares)", min_value=1.0, value=1.0, step=0.1)

# Safety Logic Display
if action == "Buy":
    est_price = 200 # Placeholder (In real app, fetch live price here)
    st.info(f"Approx Cost: ~${est_price * qty} (Ensure you have Buying Power)")
    
if st.button("🚀 Submit Order"):
    # SAFETY CHECK: PREVENT OVERSPENDING
    if action == "Buy" and (qty * 10) > power: # Very rough check
        st.error("❌ Safety Stop: You likely don't have enough Buying Power.")
    else:
        success, msg = place_trade(symbol, qty, action)
        if success:
            st.success(msg)
            st.rerun() # Refresh page to show new data
        else:
            st.error(f"Failed: {msg}")

# 3. BOTTOM SECTION: Current Positions
st.divider()
st.subheader("📊 Current Holdings")
df_positions = get_positions()

if not df_positions.empty:
    st.dataframe(df_positions, use_container_width=True)
else:
    st.info("You hold no positions currently.")

# Auto-refresh button (Streamlit doesn't auto-refresh by default to save resources)
if st.button("🔄 Refresh Data"):
    st.rerun()