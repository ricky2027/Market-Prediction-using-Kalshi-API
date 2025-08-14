import streamlit as st
import requests, time, os
from dotenv import load_dotenv
from streamlit_searchbox import st_searchbox

# Load environment variables from .env
load_dotenv()

# -------------------------------
# App Configuration
# -------------------------------
st.set_page_config(page_title="Prediction Market Assistant", layout="wide")
st.header("Prediction Market Assistant")

# API base endpoint for Kalshi events
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"

# -------------------------------
# Cached API Helper Functions
# -------------------------------
@st.cache_data(show_spinner=False)
def fetch_events_page(cursor: str | None = None, limit: int = 200, with_nested_markets: bool = False):
    """Fetch a single page of events from the Kalshi API."""
    params = {
        "limit": limit,
        "with_nested_markets": str(with_nested_markets).lower()
    }
    if cursor:
        params["cursor"] = cursor
    r = requests.get(f"{API_BASE}/events", params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    return data.get("events", []), data.get("cursor", "")

@st.cache_data(show_spinner=False)
def fetch_event_detail(event_ticker: str):
    """Fetch details for a single event, including nested markets."""
    url = f"{API_BASE}/events/{event_ticker}"
    r = requests.get(url, params={"with_nested_markets": "true"}, timeout=30)
    if r.status_code == 200:
        j = r.json()
        evt = j.get("event", j)
        return evt
    return None

# -------------------------------
# First Page Bootstrap
# -------------------------------
if "events" not in st.session_state:
    start = time.time()
    first_events, next_cur = fetch_events_page(limit=200, with_nested_markets=False)
    st.session_state.events = first_events
    st.session_state.next_cursor = next_cur
    st.session_state.load_time = time.time() - start

st.caption(f"Loaded {len(st.session_state.events)} events in {st.session_state.load_time:.2f} seconds")

# -------------------------------
# Controls: Load More Button & Category Selector
# -------------------------------
col1, col2, col3 = st.columns([2,1,1])

# Search suggestion function for typeahead
def search_events(search_term: str):
    all_titles = [e.get("title", "") for e in st.session_state.events]
    return [t for t in all_titles if search_term.lower() in t.lower()]

with col1:
    selected_title = st_searchbox(
        search_function=search_events,
        placeholder="Search Events...",
        key="searchbox"
    )

with col2:
    if st.button("Load more"):
        with st.spinner("Fetching more events…"):
            more_events, next_cur = fetch_events_page(cursor=st.session_state.next_cursor, limit=200, with_nested_markets=False)
            st.session_state.events.extend(more_events)
            st.session_state.next_cursor = next_cur

with col3:
    st.write("")
    st.write(f"Next page available: {'Yes' if st.session_state.next_cursor else 'No'}")

# Group events by category
categories = {}
for event in st.session_state.events:
    cat = event.get("category", "Uncategorized") or "Uncategorized"
    categories.setdefault(cat, []).append(event)

category_selectbox = st.selectbox("Categories", sorted(categories.keys()) if categories else ["—"], index=0 if categories else 0)

# -------------------------------
# Analysis Dialog
# -------------------------------
@st.dialog("Analysis")
def display_analysis(analysis):
    st.write(analysis)

def evaluate_bet(**data):
    analysis = f"(Demo) Evaluate {data.get('ticker', 'UNKNOWN')}:\n\n" + data.get("context", "No context provided.")
    display_analysis(analysis)


# -------------------------------
# -------------------------------
# Search Results Rendering + Event Details
# -------------------------------
if selected_title:
    # Find the event object from loaded events
    selected_event_obj = next((e for e in st.session_state.events if e.get("title") == selected_title), None)
    
    if selected_event_obj:
        event_ticker = selected_event_obj.get("event_ticker", "")
        
        with st.spinner("Fetching event details..."):
            detail = fetch_event_detail(event_ticker)
        
        if detail:
            # Display Event Basic Info
            st.subheader(detail.get("title", "Untitled Event"))
            st.caption(f"Category: {detail.get('category', 'N/A')} | Ticker: {detail.get('event_ticker', 'N/A')}")
            if detail.get("sub_title"):
                st.write(f"**Subtitle:** {detail['sub_title']}")
            
            st.write(f"**Mutually Exclusive:** {detail.get('mutually_exclusive', False)}")
            st.write(f"**Series Ticker:** {detail.get('series_ticker', 'N/A')}")
            st.write(f"**Strike Date:** {detail.get('strike_date', 'N/A')}")
            st.write(f"**Strike Period:** {detail.get('strike_period', 'N/A')}")
            st.write(f"**Price Level Structure:** {detail.get('price_level_structure', 'N/A')}")

            st.markdown("---")
            st.markdown("### Markets")

            # Loop through markets in detail
            markets = detail.get("markets", [])
            for m in markets:
                st.markdown(f"#### {m.get('title', '(no title)')} — `{m.get('ticker')}`")
                st.caption(m.get("subtitle", "No subtitle"))

                # Show market prices
                st.write(f"Yes Bid: {m.get('yes_bid', '—')} | Yes Ask: {m.get('yes_ask', '—')}")
                st.write(f"No Bid: {m.get('no_bid', '—')} | No Ask: {m.get('no_ask', '—')}")
                st.write(f"Last Price: {m.get('last_price', '—')} | Volume 24h: {m.get('volume_24h', '—')}")
                st.write(f"Open Interest: {m.get('open_interest', '—')} | Liquidity: {m.get('liquidity', '—')}")
                st.write(f"Status: {m.get('status', '—')} | Expiration: {m.get('expiration_time', '—')}")
                
                # Optional rule links
                if m.get("rules_primary"):
                    st.markdown(f"[Primary Rules]({m['rules_primary']})")
                if m.get("rules_secondary"):
                    st.markdown(f"[Secondary Rules]({m['rules_secondary']})")

                # Add Evaluate Button
                bet_md = f"Yes Bid: {m.get('yes_bid')} | Yes Ask: {m.get('yes_ask')} | No Bid: {m.get('no_bid')} | No Ask: {m.get('no_ask')}"
                st.button(
                    "Evaluate Bet",
                    key=f"eval_{m.get('ticker', '')}",
                    on_click=evaluate_bet,
                    kwargs={"ticker": m.get("ticker", ""), "context": bet_md}
                )
        else:
            st.error("Failed to fetch event details.")


# -------------------------------
# Developer Notes
# -------------------------------
with st.expander("Why this loads faster now"):
    st.write(
        "- Only the first page is fetched on startup (no nested markets).\n"
        "- More pages are fetched only when you click **Load more**.\n"
        "- Full market details are fetched **only** for events that match your search and are being rendered."
    )
