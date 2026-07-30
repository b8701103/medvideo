import datetime
import os
import sqlite3
import pandas as pd
import streamlit as st

# 1. 頁面設定（手機優化）
st.set_page_config(
    page_title="影片庫管理員",
    page_icon="🎬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.title("🎬 手機影片管理 App")
st.caption("📱 快速建立標籤、分類搜尋與管理個人影片庫")

# 建立影片儲存目錄
MEDIA_DIR = "uploaded_videos"
os.makedirs(MEDIA_DIR, exist_ok=True)


# 2. SQLite 資料庫初始化
def init_db():
    conn = sqlite3.connect("video_library.db")
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT,
            tags TEXT,
            file_path TEXT,
            rating INTEGER,
            note TEXT,
            created_at TEXT
        )
    """
    )
    conn.commit()
    conn.close()


init_db()


# 資料庫操作函式
def add_video(title, category, tags, file_path, rating, note):
    conn = sqlite3.connect("video_library.db")
    c = conn.cursor()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute(
        """
        INSERT INTO videos (title, category, tags, file_path, rating, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        (title, category, tags, file_path, rating, note, now),
    )
    conn.commit()
    conn.close()


def get_videos(category_filter="全部", search_keyword=""):
    conn = sqlite3.connect("video_library.db")
    query = "SELECT * FROM videos WHERE 1=1"
    params = []

    if category_filter != "全部":
        query += " AND category = ?"
        params.append(category_filter)

    if search_keyword:
        query += " AND (title LIKE ? OR tags LIKE ? OR note LIKE ?)"
        keyword = f"%{search_keyword}%"
        params.extend([keyword, keyword, keyword])

    query += " ORDER BY id DESC"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def delete_video(video_id, file_path):
    conn = sqlite3.connect("video_library.db")
    c = conn.cursor()
    c.execute("DELETE FROM videos WHERE id = ?", (video_id,))
    conn.commit()
    conn.close()

    # 刪除實體檔案
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            pass


# 分類選項
CATEGORIES = [
    "肩",
    "頸",
    "腰",
    "腕",
    "肘",
    "髖",
    "膝",
    "踝",
    "其他",
]

# --- 介面分頁 (Tabs) ---
tab_view, tab_add, tab_manage = st.tabs(
    ["🔍 瀏覽與播放", "➕ 新增影片", "⚙️ 資料管理"]
)

# ---------------------------------------------------------
# TAB 1: 瀏覽與搜尋影片
# ---------------------------------------------------------
with tab_view:
    # 手機搜尋過濾區
    col1, col2 = st.columns([1, 1])
    with col1:
        selected_cat = st.selectbox("📂 分類篩選", ["全部"] + CATEGORIES)
    with col2:
        search_kw = st.text_input("🔎 關鍵字搜尋", "")

    videos_df = get_videos(selected_cat, search_kw)

    if videos_df.empty:
        st.info("💡 目前沒有符合條件的影片記錄，請點選『新增影片』頁籤建立。")
    else:
        st.caption(f"共找到 {len(videos_df)} 部影片")

        for _, row in videos_df.iterrows():
            with st.expander(
                f"🎥 {row['title']} | {row['category']} {'⭐'*row['rating']}",
                expanded=False,
            ):
                # 如果有影片檔案，提供線上預覽播放
                if row["file_path"] and os.path.exists(row["file_path"]):
                    st.video(row["file_path"])
                elif row["file_path"]:
                    st.warning("⚠️ 實體檔案已搬移或不存在。")

                st.markdown(f"**🏷️ 標籤：** `{row['tags']}`")
                st.markdown(f"**📝 備註：** {row['note']}")
                st.caption(f"🕒 建立時間：{row['created_at']}")

                if st.button(
                    "🗑️ 刪除這部影片",
                    key=f"del_{row['id']}",
                    use_container_width=True,
                ):
                    delete_video(row["id"], row["file_path"])
                    st.success("已成功刪除！")
                    st.rerun()

# ---------------------------------------------------------
# TAB 2: 新增影片資料
# ---------------------------------------------------------
with tab_add:
    st.subheader("📥 新增影片至影片庫")

    with st.form("add_video_form", clear_on_submit=True):
        title = st.text_input("影片標題 *", placeholder="例：日本北海道滑雪大通公園")
        category = st.selectbox("影片分類", CATEGORIES)
        tags = st.text_input(
            "標籤 (用逗號隔開)",
            placeholder="例：4K, SonyA74, 風景, 滑雪",
        )
        rating = st.slider("評價 / 重要程度", 1, 5, 3)
        note = st.text_area("備註說明", placeholder="記錄拍攝參數、地點或備忘內容...")

        # 支援上傳手機裡的影片檔 (MP4 / MOV)
        uploaded_file = st.file_uploader(
            "📁 上傳影片檔 (選填)", type=["mp4", "mov", "m4v"]
        )

        submit_btn = st.form_submit_button(
            "🚀 儲存至影片庫", use_container_width=True
        )

        if submit_btn:
            if not title:
                st.error("請填寫影片標題！")
            else:
                saved_path = ""
                if uploaded_file is not None:
                    # 儲存上傳的檔案
                    file_ext = uploaded_file.name.split(".")[-1]
                    filename = f"{int(datetime.datetime.now().timestamp())}.{file_ext}"
                    saved_path = os.path.join(MEDIA_DIR, filename)
                    with open(saved_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())

                add_video(
                    title, category, tags, saved_path, rating, note
                )
                st.success(f"✅ 成功新增影片：{title}")
                st.rerun()

# ---------------------------------------------------------
# TAB 3: 全覽與匯出數據
# ---------------------------------------------------------
with tab_manage:
    st.subheader("📊 影片庫數據彙整")
    all_df = get_videos()

    if not all_df.empty:
        # 展示統計指標
        col_a, col_b = st.columns(2)
        col_a.metric("總影片數", len(all_df))
        col_b.metric("實體檔案數", len([p for p in all_df["file_path"] if p]))

        st.markdown("### 📋 完整清單")
        st.dataframe(
            all_df[
                ["id", "title", "category", "tags", "rating", "created_at"]
            ],
            use_container_width=True,
        )

        # 匯出 CSV 檔案
        csv = all_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 匯出影片資料庫 (CSV)",
            data=csv,
            file_name="video_library_backup.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        st.info("尚無可管理的資料。")
