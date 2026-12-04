"""Static demo universe: Indian large/mid caps, ETFs, mutual funds, indices.

Fundamentals are illustrative placeholders in the right ballpark, labelled as
demo data everywhere they surface.
"""
from __future__ import annotations

STOCKS = [
    # symbol, name, isin, sector, industry, cap, start_price, beta, drift, vol, fundamentals
    ("RELIANCE", "Reliance Industries", "INE002A01018", "Energy", "Oil & Gas / Conglomerate", "large", 1480.0, 1.05, 0.13, 0.24, {"pe": 27.5, "pb": 2.3, "roe": 9.2, "debt_to_equity": 0.4, "dividend_yield": 0.4, "market_cap": 19_80_000}),
    ("TCS", "Tata Consultancy Services", "INE467B01029", "Information Technology", "IT Services", "large", 2900.0, 0.75, 0.10, 0.20, {"pe": 29.0, "pb": 13.5, "roe": 46.0, "debt_to_equity": 0.0, "dividend_yield": 1.6, "market_cap": 14_50_000}),
    ("INFY", "Infosys", "INE009A01021", "Information Technology", "IT Services", "large", 1250.0, 0.85, 0.09, 0.23, {"pe": 24.0, "pb": 7.2, "roe": 31.0, "debt_to_equity": 0.0, "dividend_yield": 2.4, "market_cap": 6_80_000}),
    ("HDFCBANK", "HDFC Bank", "INE040A01034", "Banking", "Private Bank", "large", 1400.0, 1.00, 0.12, 0.21, {"pe": 19.5, "pb": 2.8, "roe": 15.5, "debt_to_equity": None, "dividend_yield": 1.2, "market_cap": 13_20_000}),
    ("ICICIBANK", "ICICI Bank", "INE090A01021", "Banking", "Private Bank", "large", 780.0, 1.10, 0.16, 0.24, {"pe": 18.8, "pb": 3.2, "roe": 17.8, "debt_to_equity": None, "dividend_yield": 0.8, "market_cap": 9_20_000}),
    ("BHARTIARTL", "Bharti Airtel", "INE397D01024", "Telecom", "Telecom Services", "large", 760.0, 0.80, 0.18, 0.22, {"pe": 60.0, "pb": 9.0, "roe": 15.0, "debt_to_equity": 2.1, "dividend_yield": 0.4, "market_cap": 9_60_000}),
    ("ITC", "ITC", "INE154A01025", "FMCG", "Diversified FMCG", "large", 300.0, 0.55, 0.11, 0.17, {"pe": 26.0, "pb": 7.1, "roe": 28.0, "debt_to_equity": 0.0, "dividend_yield": 3.3, "market_cap": 5_80_000}),
    ("LT", "Larsen & Toubro", "INE018A01030", "Infrastructure", "Engineering & Construction", "large", 2100.0, 1.15, 0.15, 0.25, {"pe": 33.0, "pb": 5.0, "roe": 15.4, "debt_to_equity": 1.3, "dividend_yield": 0.9, "market_cap": 4_90_000}),
    ("SUNPHARMA", "Sun Pharmaceutical", "INE044A01036", "Healthcare", "Pharmaceuticals", "large", 950.0, 0.60, 0.14, 0.21, {"pe": 36.0, "pb": 6.0, "roe": 16.8, "debt_to_equity": 0.1, "dividend_yield": 0.8, "market_cap": 4_10_000}),
    ("TATAMOTORS", "Tata Motors", "INE155A01022", "Automobile", "Passenger & Commercial Vehicles", "large", 420.0, 1.45, 0.20, 0.34, {"pe": 8.5, "pb": 2.5, "roe": 32.0, "debt_to_equity": 1.0, "dividend_yield": 0.6, "market_cap": 2_60_000}),
    ("TITAN", "Titan Company", "INE280A01028", "Consumer Discretionary", "Jewellery & Watches", "large", 2300.0, 0.95, 0.13, 0.24, {"pe": 85.0, "pb": 25.0, "roe": 31.0, "debt_to_equity": 1.2, "dividend_yield": 0.3, "market_cap": 3_00_000}),
    ("ASIANPAINT", "Asian Paints", "INE021A01026", "Consumer Discretionary", "Paints", "large", 3100.0, 0.70, 0.02, 0.21, {"pe": 55.0, "pb": 13.0, "roe": 26.0, "debt_to_equity": 0.1, "dividend_yield": 1.1, "market_cap": 2_30_000}),
    ("BAJFINANCE", "Bajaj Finance", "INE296A01024", "Financial Services", "NBFC", "large", 6400.0, 1.30, 0.14, 0.29, {"pe": 30.0, "pb": 5.7, "roe": 22.0, "debt_to_equity": 3.9, "dividend_yield": 0.5, "market_cap": 5_60_000}),
    ("PERSISTENT", "Persistent Systems", "INE262H01021", "Information Technology", "IT Services", "mid", 3200.0, 1.20, 0.25, 0.33, {"pe": 60.0, "pb": 15.0, "roe": 24.0, "debt_to_equity": 0.0, "dividend_yield": 0.5, "market_cap": 85_000}),
    ("DIXON", "Dixon Technologies", "INE935N01020", "Consumer Discretionary", "Electronics Manufacturing", "mid", 3800.0, 1.50, 0.35, 0.40, {"pe": 110.0, "pb": 35.0, "roe": 25.0, "debt_to_equity": 0.3, "dividend_yield": 0.1, "market_cap": 95_000}),
    ("ZOMATO", "Eternal (Zomato)", "INE758T01015", "Consumer Discretionary", "Food Delivery / Quick Commerce", "large", 55.0, 1.60, 0.45, 0.48, {"pe": 300.0, "pb": 9.0, "roe": 2.0, "debt_to_equity": 0.0, "dividend_yield": 0.0, "market_cap": 2_40_000}),
    ("COALINDIA", "Coal India", "INE522F01014", "Energy", "Mining", "large", 230.0, 0.70, 0.16, 0.26, {"pe": 7.5, "pb": 3.0, "roe": 45.0, "debt_to_equity": 0.1, "dividend_yield": 6.2, "market_cap": 2_50_000}),
    ("IRCTC", "IRCTC", "INE335Y01020", "Consumer Discretionary", "Travel Services", "mid", 650.0, 1.10, 0.08, 0.30, {"pe": 55.0, "pb": 20.0, "roe": 40.0, "debt_to_equity": 0.0, "dividend_yield": 0.9, "market_cap": 65_000}),
]

ETFS = [
    ("NIFTYBEES", "Nippon India Nifty 50 BeES", "INF204KB14I2", "Index ETF", 180.0, 1.0, 0.13, 0.16),
    ("GOLDBEES", "Nippon India Gold BeES", "INF204KB17I5", "Gold ETF", 45.0, 0.05, 0.14, 0.13),
]

INDICES = [
    ("NIFTY", "NIFTY 50", 17500.0, 0.13, 0.16),
    ("SENSEX", "S&P BSE SENSEX", 59000.0, 0.13, 0.155),
    ("BANKNIFTY", "NIFTY BANK", 40500.0, 0.14, 0.20),
    ("NIFTYMIDCAP150", "NIFTY MIDCAP 150", 11500.0, 0.20, 0.21),
    ("NIFTYIT", "NIFTY IT", 29000.0, 0.11, 0.22),
]

# Mutual funds: scheme_code is the real AMFI/mfapi code for NAV refresh.
MUTUAL_FUNDS = [
    {
        "symbol": "MF-PPFAS-FLEXI", "scheme_code": "122639", "name": "Parag Parikh Flexi Cap Fund - Direct Growth",
        "amc": "PPFAS Mutual Fund", "category": "Equity: Flexi Cap", "nav": 72.0, "expense_ratio": 0.63, "aum_crore": 85000, "risk": "Very High", "benchmark": "NIFTY 500 TRI",
        "drift": 0.16, "vol": 0.15,
        "constituents": [("HDFCBANK", 8.0), ("BAJFINANCE", 6.0), ("ICICIBANK", 5.5), ("ITC", 5.0), ("COALINDIA", 4.5), ("INFY", 2.0), ("ALPHABET", 6.0), ("META", 5.0), ("MICROSOFT", 4.0)],
    },
    {
        "symbol": "MF-MIRAE-LARGE", "scheme_code": "118834", "name": "Mirae Asset Large Cap Fund - Direct Growth",
        "amc": "Mirae Asset", "category": "Equity: Large Cap", "nav": 105.0, "expense_ratio": 0.54, "aum_crore": 38000, "risk": "Very High", "benchmark": "NIFTY 100 TRI",
        "drift": 0.13, "vol": 0.16,
        "constituents": [("HDFCBANK", 9.5), ("ICICIBANK", 7.5), ("RELIANCE", 7.0), ("INFY", 5.5), ("TCS", 4.0), ("LT", 4.0), ("BHARTIARTL", 3.5), ("ITC", 3.0), ("SUNPHARMA", 2.5), ("TITAN", 2.0)],
    },
    {
        "symbol": "MF-AXIS-BLUECHIP", "scheme_code": "120465", "name": "Axis Bluechip Fund - Direct Growth",
        "amc": "Axis Mutual Fund", "category": "Equity: Large Cap", "nav": 60.0, "expense_ratio": 0.68, "aum_crore": 33000, "risk": "Very High", "benchmark": "NIFTY 50 TRI",
        "drift": 0.11, "vol": 0.16,
        "constituents": [("HDFCBANK", 9.0), ("ICICIBANK", 8.5), ("RELIANCE", 6.0), ("INFY", 6.0), ("TCS", 5.0), ("BAJFINANCE", 5.0), ("BHARTIARTL", 4.5), ("LT", 3.0), ("TITAN", 2.5), ("ASIANPAINT", 2.0)],
    },
    {
        "symbol": "MF-KOTAK-MIDCAP", "scheme_code": "112257", "name": "Kotak Emerging Equity Fund - Direct Growth",
        "amc": "Kotak Mahindra", "category": "Equity: Mid Cap", "nav": 120.0, "expense_ratio": 0.38, "aum_crore": 50000, "risk": "Very High", "benchmark": "NIFTY Midcap 150 TRI",
        "drift": 0.19, "vol": 0.20,
        "constituents": [("PERSISTENT", 4.0), ("DIXON", 3.0), ("IRCTC", 2.0), ("SUPREME", 3.5), ("CUMMINS", 3.0), ("SOLAR", 3.0), ("OBEROI", 2.5)],
    },
    {
        "symbol": "MF-SBI-GILT", "scheme_code": "119723", "name": "SBI Magnum Gilt Fund - Direct Growth",
        "amc": "SBI Mutual Fund", "category": "Debt: Gilt", "nav": 65.0, "expense_ratio": 0.46, "aum_crore": 10000, "risk": "Moderate", "benchmark": "CRISIL Dynamic Gilt Index",
        "drift": 0.07, "vol": 0.04,
        "constituents": [("GSEC2033", 40.0), ("GSEC2036", 30.0), ("GSEC2029", 20.0)],
    },
]

EXTRA_NAMES = {
    "ALPHABET": "Alphabet Inc", "META": "Meta Platforms", "MICROSOFT": "Microsoft", "SUPREME": "Supreme Industries", "CUMMINS": "Cummins India",
    "SOLAR": "Solar Industries", "OBEROI": "Oberoi Realty", "GSEC2033": "7.18% GS 2033", "GSEC2036": "7.10% GS 2036", "GSEC2029": "7.26% GS 2029",
}

NEWS = [
    ("RBI holds repo rate at 5.50%, signals data-dependent path", "Business Standard", "RBI kept the policy rate unchanged and retained a neutral stance; bond yields eased 4 bps.", 0.2, [], ["Banking", "Financial Services"]),
    ("TCS Q2 margin expands on deal ramp-ups; attrition at multi-year low", "Mint", "TCS reported 24.6% operating margin and a strong order book, though revenue growth stayed muted.", 0.5, ["TCS"], ["Information Technology"]),
    ("Reliance Jio tariff hike lifts ARPU expectations", "Economic Times", "Analysts raised ARPU estimates after the 12-25% tariff revision across prepaid plans.", 0.6, ["RELIANCE", "BHARTIARTL"], ["Telecom", "Energy"]),
    ("HDFC Bank deposit growth outpaces loans; NIM steady", "Moneycontrol", "Deposits grew 15% YoY, helping the bank bring its credit-deposit ratio closer to pre-merger levels.", 0.4, ["HDFCBANK"], ["Banking"]),
    ("Tata Motors JLR warns of tariff headwinds in FY26", "Reuters", "JLR flagged a 100-150 bps margin impact from US tariffs; domestic PV volumes also softened.", -0.6, ["TATAMOTORS"], ["Automobile"]),
    ("Asian Paints loses share to Birla Opus as price war intensifies", "Economic Times", "Volume growth slowed to low single digits while the new entrant expanded dealer reach.", -0.5, ["ASIANPAINT"], ["Consumer Discretionary"]),
    ("Nifty IT slides 2% as US BFSI clients defer discretionary spend", "CNBC-TV18", "Mid-cap IT names fell the most; Persistent and Coforge dropped 3-4%.", -0.5, ["INFY", "TCS", "PERSISTENT"], ["Information Technology"]),
    ("Coal India dispatches up 6%; dividend yield stays above 6%", "Mint", "Record e-auction premiums supported cash flows ahead of the interim dividend.", 0.4, ["COALINDIA"], ["Energy"]),
    ("Dixon Technologies wins new display fab PLI approval", "Business Standard", "The approval adds to Dixon's mobile and IT hardware pipeline; stock up 5%.", 0.7, ["DIXON"], ["Consumer Discretionary"]),
    ("SEBI tightens F&O norms; weekly expiries cut to one per exchange", "Reuters", "Retail participation in index options expected to fall; brokers' revenue guidance trimmed.", -0.3, [], ["Financial Services"]),
    ("Bajaj Finance AUM crosses 4 lakh crore; credit costs inch up", "Moneycontrol", "Management guided for 24-26% AUM growth with credit costs at the upper end of 1.85-1.95%.", 0.1, ["BAJFINANCE"], ["Financial Services"]),
    ("Zomato quick-commerce losses widen as Blinkit adds 200 dark stores", "Economic Times", "Blinkit's contribution margin turned negative on expansion; food delivery remained profitable.", -0.4, ["ZOMATO"], ["Consumer Discretionary"]),
    ("Sun Pharma's specialty portfolio grows 18%; US generics stable", "Mint", "Ilumya and Winlevi drove specialty sales; management maintained high-teens growth guidance.", 0.5, ["SUNPHARMA"], ["Healthcare"]),
    ("Government capex up 27% in H1; L&T order inflows at record", "Business Standard", "Infrastructure and defence orders drove a 40% jump in L&T's order book.", 0.6, ["LT"], ["Infrastructure"]),
    ("FIIs sell 12,000 crore in a week; DIIs absorb the flow", "CNBC-TV18", "Foreign outflows continued on valuation concerns while domestic SIP flows hit a record 26,000 crore.", -0.2, [], []),
]
