import calendar
import datetime
import pandas as pd
from serpapi import GoogleSearch
import streamlit as st

st.set_page_config(
    page_title="機票比價小幫手", page_icon="✈️", layout="wide"
)

st.title("✈️ 自訂航線「早去晚回」自動比價器")
st.caption("自由選擇出發地、目的地與月份，自動配對單程最低價組合 (僅限直飛)")

# 常見機場清單 (顯示名稱 : IATA代碼)
AIRPORTS = {
    "台北桃園 (TPE)": "TPE",
    "台北松山 (TSA)": "TSA",
    "高雄小港 (KHH)": "KHH",
    "東京成田 (NRT)": "NRT",
    "東京羽田 (HND)": "HND",
    "大阪關西 (KIX)": "KIX",
    "沖繩那霸 (OKA)": "OKA",
    "福岡 (FUK)": "FUK",
    "札幌新千歲 (CTS)": "CTS",
    "首爾仁川 (ICN)": "ICN",
    "釜山金海 (PUS)": "PUS",
    "曼谷素萬那普 (BKK)": "BKK",
    "其他 (自訂代碼)": "CUSTOM",
}
AIRPORT_NAMES = list(AIRPORTS.keys())

# 星期對照表 (0 = 週一, ..., 6 = 週日)
WEEKDAYS = {
    "星期一": 0,
    "星期二": 1,
    "星期三": 2,
    "星期四": 3,
    "星期五": 4,
    "星期六": 5,
    "星期日": 6,
}
WEEKDAY_NAMES = list(WEEKDAYS.keys())

# 側邊欄設定
st.sidebar.header("搜尋條件設定")
serpapi_key = st.sidebar.text_input("SerpApi Key", type="password")

# 1. 出發與目的地設定
st.sidebar.subheader("🛫 航線設定")
col_origin, col_dest = st.sidebar.columns(2)

with col_origin:
    origin_choice = st.selectbox(
        "出發城市/機場", AIRPORT_NAMES, index=0
    )  # 預設桃園 TPE
    if AIRPORTS[origin_choice] == "CUSTOM":
        dep_code = st.text_input("輸入出發機場代碼", "TPE").upper()
    else:
        dep_code = AIRPORTS[origin_choice]

with col_dest:
    dest_choice = st.selectbox(
        "到達城市/機場", AIRPORT_NAMES, index=3
    )  # 預設成田 NRT
    if AIRPORTS[dest_choice] == "CUSTOM":
        arr_code = st.text_input("輸入到達機場代碼", "NRT").upper()
    else:
        arr_code = AIRPORTS[dest_choice]

st.sidebar.divider()

# 2. 自訂出發與回程星期
st.sidebar.subheader("📅 星期與日期設定")
col_dep_w, col_ret_w = st.sidebar.columns(2)
with col_dep_w:
    dep_weekday_str = st.selectbox(
        "去程星期", WEEKDAY_NAMES, index=5
    )  # 預設星期六
with col_ret_w:
    ret_weekday_str = st.selectbox(
        "回程星期", WEEKDAY_NAMES, index=1
    )  # 預設星期二

# 指定年份與月份選單
today = datetime.date.today()
current_year = today.year

col_y, col_m = st.sidebar.columns(2)
with col_y:
    selected_year = st.selectbox(
        "年份", [current_year, current_year + 1], index=0
    )
with col_m:
    selected_month = st.selectbox(
        "月份", list(range(1, 13)), index=today.month - 1
    )

st.sidebar.divider()

# 3. 出發時間過濾
st.sidebar.subheader("⏰ 時段條件")
col1, col2 = st.sidebar.columns(2)
with col1:
    out_start = st.number_input("去程最早(時)", 0, 23, 4)
    out_end = st.number_input("去程最晚(時)", 0, 23, 13)
with col2:
    ret_start = st.number_input("回程最早(時)", 0, 23, 14)
    ret_end = st.number_input("回程最晚(時)", 0, 23, 23)


def get_month_date_pairs(year, month, dep_weekday, ret_weekday):
    """計算指定年份與月份內，所有符合『去程星期』的出發日，及其對應的『回程星期』日期"""
    num_days = calendar.monthrange(year, month)[1]
    today_date = datetime.date.today()

    pairs = []
    for day in range(1, num_days + 1):
        dep_date = datetime.date(year, month, day)

        if dep_date < today_date:
            continue

        if dep_date.weekday() == dep_weekday:
            days_until_ret = (ret_weekday - dep_weekday) % 7
            ret_date = dep_date + datetime.timedelta(days=days_until_ret)

            pairs.append(
                (
                    dep_date.strftime("%Y-%m-%d"),
                    ret_date.strftime("%Y-%m-%d"),
                    dep_weekday_str,
                    ret_weekday_str,
                )
            )
    return pairs


def search_oneway_flights(departure, arrival, date, api_key):
    params = {
        "engine": "google_flights",
        "departure_id": departure,
        "arrival_id": arrival,
        "outbound_date": date,
        "currency": "TWD",
        "hl": "zh-TW",
        "type": "2",
        "stops": "0",  # API 參數：強制直飛
        "api_key": api_key,
    }
    search = GoogleSearch(params)
    results = search.get_dict()

    flights = []
    all_f = results.get("best_flights", []) + results.get("other_flights", [])
    for item in all_f:
        price = item.get("price")
        legs = item.get("flights", [])

        if not legs or price is None:
            continue

        # 雙重過濾：嚴格過濾轉機
        if len(legs) != 1 or "layovers" in item:
            continue

        leg = legs[0]
        airline = leg.get("airline", "未知航空")
        dep_time = leg.get("departure_airport", {}).get("time", "")
        arr_time = leg.get("arrival_airport", {}).get("time", "")

        hour = None
        if dep_time:
            tp = dep_time.split(" ")[1] if " " in dep_time else dep_time
            try:
                hour = int(tp.split(":")[0])
            except:
                pass

        flights.append(
            {
                "price": price,
                "airline": airline,
                "dep_time": dep_time,
                "arr_time": arr_time,
                "hour": hour,
            }
        )
    return flights


if st.button("🚀 開始搜尋比價", type="primary"):
    if not serpapi_key:
        st.error("請先輸入 SerpApi Key！")
    elif dep_code == arr_code:
        st.error("出發機場與目的地機場不能相同！")
    else:
        dep_idx = WEEKDAYS[dep_weekday_str]
        ret_idx = WEEKDAYS[ret_weekday_str]

        date_pairs = get_month_date_pairs(
            selected_year, selected_month, dep_idx, ret_idx
        )

        if not date_pairs:
            st.warning(
                f"⚠️ {selected_year} 年 {selected_month} 月份無符合條件的未來日期組合（或該月份出發日已過）。"
            )
        else:
            st.info(
                f"🗓️ 航線：**{dep_code} ↔ {arr_code}**｜已找出 {selected_year} 年 {selected_month} 月份共 {len(date_pairs)} 組符合條件的行程"
            )

            for out_date, ret_date, dep_str, ret_str in date_pairs:
                st.subheader(
                    f"📅 行程：{out_date} ({dep_str}) ➔ {ret_date} ({ret_str})"
                )

                with st.spinner(f"抓取 {dep_code} ↔ {arr_code} 航班資料中..."):
                    # 去程：出發地 ➔ 目的地
                    out_flights = search_oneway_flights(
                        dep_code, arr_code, out_date, serpapi_key
                    )
                    # 回程：目的地 ➔ 出發地
                    ret_flights = search_oneway_flights(
                        arr_code, dep_code, ret_date, serpapi_key
                    )

                    valid_out = [
                        f
                        for f in out_flights
                        if f["hour"] is not None
                        and out_start <= f["hour"] <= out_end
                    ]
                    valid_ret = [
                        f
                        for f in ret_flights
                        if f["hour"] is not None
                        and ret_start <= f["hour"] <= ret_end
                    ]

                    if not valid_out or not valid_ret:
                        st.warning("❌ 查無符合時間條件的直飛組合")
                        continue

                    combos = []
                    for o in valid_out:
                        for r in valid_ret:
                            combos.append(
                                {
                                    "總價(NT$)": o["price"] + r["price"],
                                    "去程航空": o["airline"],
                                    "去程時間": f"{o['dep_time']} ➔ {o['arr_time']}",
                                    "去程票價": o["price"],
                                    "回程航空": r["airline"],
                                    "回程時間": f"{r['dep_time']} ➔ {r['arr_time']}",
                                    "回程票價": r["price"],
                                }
                            )

                    combos.sort(key=lambda x: x["總價(NT$)"])
                    df = pd.DataFrame(combos[:5])  # 顯示前 5 便宜組合
                    st.dataframe(df, use_container_width=True)
                    st.divider()
