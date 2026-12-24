import datetime
import json
import uuid
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
import japanize_matplotlib
import gspread
from google.oauth2.service_account import Credentials

# -------------------------------------------------------------
# ページ基本設定
# -------------------------------------------------------------
st.set_page_config(
    page_title="ふたりぐらし家計簿",
    page_icon="🌟",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# -------------------------------------------------------------
# キキララ風（リトルツインスターズ）パステルカラーパレット
# -------------------------------------------------------------
BG_COLOR      = "#FFF8FA"  # グラフ用のやわらかいミルクピンク背景
CARD_BG       = "rgba(255, 255, 255, 0.88)"
TEXT_MAIN     = "#6E5B53"  # 優しいブラウン
TEXT_SUB      = "#9A8780"
ACCENT_BLUE   = "#8EC5E8"  # キキのパステルブルー
ACCENT_PINK   = "#F4A7B9"  # ララのパステルピンク
ACCENT_PURPLE = "#C3B1E1"  # クマさんのラベンダー
ACCENT_YELLOW = "#F6E08B"  # お星さまのパステルイエロー
ACCENT_MINT   = "#A9D6C9"  # ゾウさんのパステルミント
LINE_COLOR    = "#F2D7DF"

CATEGORY_COLORS = {
    "食料品": "#A9D6C9",  # パステルミント
    "外食":   "#F4A7B9",  # パステルピンク
    "日用品": "#8EC5E8",  # パステルブルー
    "光熱費": "#F6E08B",  # パステルイエロー
    "家賃":   "#C3B1E1",  # パステルラベンダー
    "交通費": "#B5D8F0",  # ベビーブルー
    "娯楽費": "#F7C6D0",  # ベビーピンク
    "嗜好品": "#D4C5EA",  # ライトラベンダー
    "その他": "#E6DCE0"   # ミルキーグレー
}

plt.rcParams['axes.unicode_minus'] = False

# -------------------------------------------------------------
# キキララ風デザインCSS（グラデーション背景・均等カード・ボタン修正込み）
# -------------------------------------------------------------
st.markdown(f"""
<style>
    .stApp {{
        background: linear-gradient(180deg, #DCF2FD 0%, #FFF8D8 48%, #FFE8F1 100%);
        color: {TEXT_MAIN};
    }}
    h1, h2, h3, h4, p, span, label, div {{
        color: {TEXT_MAIN};
    }}
    .metric-card {{
        background-color: {CARD_BG};
        border: 2px solid {LINE_COLOR};
        border-radius: 18px;
        padding: 16px 18px;
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(244, 167, 185, 0.18);
        min-height: 118px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }}
    .metric-title {{
        font-size: 0.85rem;
        font-weight: bold;
        color: {TEXT_SUB};
        margin-bottom: 6px;
    }}
    .metric-value {{
        font-size: 1.35rem;
        font-weight: bold;
    }}
    .metric-sub {{
        font-size: 0.82rem;
        margin-top: 4px;
        color: {TEXT_SUB};
    }}
    .setting-row-card {{
        background-color: rgba(255, 255, 255, 0.85);
        border: 1.5px solid #F2D7DF;
        border-radius: 14px;
        padding: 10px 14px;
        margin-bottom: 6px;
        box-shadow: 0 2px 6px rgba(195, 177, 225, 0.12);
    }}

    /* 通常のボタン（削除・更新・固定費一括反映など） */
    div.stButton > button,
    div.stFormSubmitButton > button {{
        border-radius: 20px !important;
        border: 1.5px solid {ACCENT_PINK} !important;
        background-color: #FFFFFF !important;
        color: {TEXT_MAIN} !important;
        font-weight: bold !important;
        box-shadow: 0 2px 6px rgba(244, 167, 185, 0.2) !important;
        transition: all 0.2s ease !important;
    }}
    div.stButton > button *,
    div.stFormSubmitButton > button * {{
        color: {TEXT_MAIN} !important;
    }}
    div.stButton > button:hover,
    div.stFormSubmitButton > button:hover {{
        background-color: #FFF0F5 !important;
        border-color: {ACCENT_BLUE} !important;
    }}

    /* 目立たせたいメインボタン（＋追加・追加する・ログイン・この年月から適用） */
    div.stButton > button[kind="primary"],
    div.stFormSubmitButton > button[kind="primary"],
    div.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"] {{
        background: linear-gradient(90deg, {ACCENT_PINK} 0%, {ACCENT_PURPLE} 100%) !important;
        border: none !important;
        color: #FFFFFF !important;
    }}
    div.stButton > button[kind="primary"] *,
    div.stFormSubmitButton > button[kind="primary"] *,
    div.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"] * {{
        color: #FFFFFF !important;
    }}

    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
    }}
    .stTabs [data-baseweb="tab"] {{
        background-color: rgba(255, 255, 255, 0.75);
        border-radius: 16px 16px 0 0;
        padding: 8px 16px;
        border: 1.5px solid {LINE_COLOR};
        border-bottom: none;
    }}
    .stTabs [aria-selected="true"] {{
        background-color: #FFFFFF !important;
        border-color: {ACCENT_PINK} !important;
    }}
    div[data-testid="stExpander"] {{
        background-color: rgba(255, 255, 255, 0.85);
        border-radius: 16px;
        border: 1.5px solid {LINE_COLOR};
    }}
</style>
""", unsafe_allow_html=True)

# -------------------------------------------------------------
# パスワード認証ロック（2人だけがアクセスできるようにする）
# -------------------------------------------------------------
def check_password():
    if st.session_state.get("authenticated", False):
        return True

    st.markdown("<br><br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col2:
        st.markdown(f"""
        <div class="metric-card" style="text-align:center; padding: 28px 24px;">
            <h3 style="margin-bottom:4px;">🌟 ふたりぐらし家計簿 ☁️</h3>
            <p style="font-size:0.88rem; color:{TEXT_SUB}; margin-bottom:16px;">2人専用の家計簿だよ。合言葉を入れてね</p>
        </div>
        """, unsafe_allow_html=True)
        pwd = st.text_input("合言葉（パスワード）", type="password")
        if st.button("ログイン ✨", type="primary", use_container_width=True):
            if pwd == st.secrets["app_password"]:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("合言葉が違うみたい！")
    return False

if not check_password():
    st.stop()

# -------------------------------------------------------------
# Googleスプレッドシート接続 ＆ データ読み書き
# -------------------------------------------------------------
@st.cache_resource
def get_spreadsheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]), scopes=scopes
    )
    gc = gspread.authorize(creds)
    return gc.open_by_url(st.secrets["spreadsheet_url"])

def get_or_create_ws(sh, title, headers):
    try:
        ws = sh.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=title, rows=1000, cols=len(headers))
        ws.append_row(headers)
    return ws

def load_data_from_sheets():
    sh = get_spreadsheet()

    # 1. 明細 (transactions)
    ws_tx = get_or_create_ws(sh, "transactions", ["id", "date", "payer", "category", "amount", "memo"])
    tx_records = ws_tx.get_all_records()
    transactions = []
    for r in tx_records:
        if r.get("id") != "":
            transactions.append({
                "id": str(r["id"]),
                "date": str(r["date"]),
                "payer": str(r["payer"]),
                "category": str(r["category"]),
                "amount": int(r["amount"]),
                "memo": str(r["memo"])
            })

    # 2. 期間設定 (base_settings)
    ws_base = get_or_create_ws(sh, "base_settings", ["start_ym", "kazu_target", "tama_target"])
    base_records = ws_base.get_all_records()
    if not base_records:
        base_settings = [{"start_ym": "2026-01", "kazu_target": 60000, "tama_target": 60000}]
        ws_base.append_row(["2026-01", 60000, 60000])
    else:
        base_settings = [
            {"start_ym": str(r["start_ym"]), "kazu_target": int(r["kazu_target"]), "tama_target": int(r["tama_target"])}
            for r in base_records if r.get("start_ym") != ""
        ]

    # 3. 固定費 (fixed_rules)
    ws_fix = get_or_create_ws(sh, "fixed_rules", ["name", "amount", "category", "payer", "day"])
    fix_records = ws_fix.get_all_records()
    fixed_rules = [
        {"name": str(r["name"]), "amount": int(r["amount"]), "category": str(r["category"]), "payer": str(r["payer"]), "day": int(r.get("day", 1))}
        for r in fix_records if r.get("name") != ""
    ]

    # 4. 精算状況 (settlements)
    ws_set = get_or_create_ws(sh, "settlements", ["ym", "kazu", "tama"])
    set_records = ws_set.get_all_records()
    settlements = {}
    for r in set_records:
        if r.get("ym") != "":
            settlements[str(r["ym"])] = {
                "kazu": str(r["kazu"]).upper() == "TRUE",
                "tama": str(r["tama"]).upper() == "TRUE"
            }

    # 5. 初期残高などの単一設定 (meta)
    ws_meta = get_or_create_ws(sh, "meta", ["key", "value"])
    meta_records = ws_meta.get_all_records()
    initial_balance = 0
    for r in meta_records:
        if r.get("key") == "initial_balance":
            initial_balance = int(r["value"])

    return {
        "initial_balance": initial_balance,
        "transactions": transactions,
        "base_settings": base_settings,
        "fixed_rules": fixed_rules,
        "settlements": settlements,
        "categories": list(CATEGORY_COLORS.keys())
    }

def save_data_to_sheets(data):
    sh = get_spreadsheet()

    # 1. transactions
    ws_tx = get_or_create_ws(sh, "transactions", ["id", "date", "payer", "category", "amount", "memo"])
    ws_tx.clear()
    rows_tx = [["id", "date", "payer", "category", "amount", "memo"]]
    for t in data.get("transactions", []):
        rows_tx.append([t["id"], t["date"], t["payer"], t["category"], int(t["amount"]), t["memo"]])
    ws_tx.update(rows_tx)

    # 2. base_settings
    ws_base = get_or_create_ws(sh, "base_settings", ["start_ym", "kazu_target", "tama_target"])
    ws_base.clear()
    rows_base = [["start_ym", "kazu_target", "tama_target"]]
    for s in data.get("base_settings", []):
        rows_base.append([s["start_ym"], int(s["kazu_target"]), int(s["tama_target"])])
    ws_base.update(rows_base)

    # 3. fixed_rules
    ws_fix = get_or_create_ws(sh, "fixed_rules", ["name", "amount", "category", "payer", "day"])
    ws_fix.clear()
    rows_fix = [["name", "amount", "category", "payer", "day"]]
    for f in data.get("fixed_rules", []):
        rows_fix.append([f["name"], int(f["amount"]), f["category"], f["payer"], int(f.get("day", 1))])
    ws_fix.update(rows_fix)

    # 4. settlements
    ws_set = get_or_create_ws(sh, "settlements", ["ym", "kazu", "tama"])
    ws_set.clear()
    rows_set = [["ym", "kazu", "tama"]]
    for ym, st_val in data.get("settlements", {}).items():
        rows_set.append([ym, "TRUE" if st_val.get("kazu") else "FALSE", "TRUE" if st_val.get("tama") else "FALSE"])
    ws_set.update(rows_set)

    # 5. meta
    ws_meta = get_or_create_ws(sh, "meta", ["key", "value"])
    ws_meta.clear()
    ws_meta.update([["key", "value"], ["initial_balance", int(data.get("initial_balance", 0))]])

def get_target_for_month(data, ym_str):
    settings = sorted(data.get("base_settings", []), key=lambda x: x["start_ym"])
    kazu_t, tama_t = 60000, 60000
    for s in settings:
        if s["start_ym"] <= ym_str:
            kazu_t = s["kazu_target"]
            tama_t = s["tama_target"]
        else:
            break
    return kazu_t, tama_t

def calculate_total_account_balance(data):
    bal = data.get("initial_balance", 0)
    settlements = data.get("settlements", {})
    for ym, status in settlements.items():
        kazu_t, tama_t = get_target_for_month(data, ym)
        k_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "かず")
        t_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "たま")
        if status.get("kazu", False):
            bal += (kazu_t - k_spent)
        if status.get("tama", False):
            bal += (tama_t - t_spent)

    joint_spent_all = sum(t["amount"] for t in data.get("transactions", []) if t["payer"] == "家計口座")
    bal -= joint_spent_all
    return bal

# -------------------------------------------------------------
# セッション状態初期化
# -------------------------------------------------------------
if "data" not in st.session_state:
    with st.spinner("スプレッドシートからデータを読み込み中... ☁️"):
        st.session_state.data = load_data_from_sheets()

today = datetime.date.today()
if "current_year" not in st.session_state:
    st.session_state.current_year = today.year
if "current_month" not in st.session_state:
    st.session_state.current_month = today.month

data = st.session_state.data

# -------------------------------------------------------------
# ヘッダー ＆ 年月ナビゲーション ＆ 最新同期ボタン
# -------------------------------------------------------------
head_l, head_r = st.columns([4, 1])
with head_l:
    st.title("🌟 ふたりぐらし家計簿 ☁️")
with head_r:
    st.write("")
    if st.button("🔄 最新に更新", use_container_width=True):
        st.session_state.data = load_data_from_sheets()
        st.rerun()

nav_col1, nav_col2, nav_col3, nav_col4 = st.columns([1.2, 1.5, 1.5, 1.2])
with nav_col1:
    if st.button("◀ 先月", use_container_width=True):
        if st.session_state.current_month == 1:
            st.session_state.current_month = 12
            st.session_state.current_year -= 1
        else:
            st.session_state.current_month -= 1
        st.rerun()

with nav_col2:
    years = list(range(2024, 2032))
    sel_year = st.selectbox(
        "年", years,
        index=years.index(st.session_state.current_year),
        label_visibility="collapsed",
        format_func=lambda x: f"{x}年"
    )
    if sel_year != st.session_state.current_year:
        st.session_state.current_year = sel_year
        st.rerun()

with nav_col3:
    months = list(range(1, 13))
    sel_month = st.selectbox(
        "月", months,
        index=months.index(st.session_state.current_month),
        label_visibility="collapsed",
        format_func=lambda x: f"{x}月"
    )
    if sel_month != st.session_state.current_month:
        st.session_state.current_month = sel_month
        st.rerun()

with nav_col4:
    if st.button("翌月 ▶", use_container_width=True):
        if st.session_state.current_month == 12:
            st.session_state.current_month = 1
            st.session_state.current_year += 1
        else:
            st.session_state.current_month += 1
        st.rerun()

ym_str = f"{st.session_state.current_year}-{st.session_state.current_month:02d}"

# -------------------------------------------------------------
# タブ切り替え
# -------------------------------------------------------------
tab_main, tab_analytics, tab_settings = st.tabs([
    "📝 今月の入力・精算",
    "📊 分析グラフ",
    "⚙️ 設定（固定費・家賃・月額）"
])

# =============================================================
# ① メイン画面（入力 & 精算）
# =============================================================
with tab_main:
    cur_txs = [t for t in data.get("transactions", []) if t["date"].startswith(ym_str)]
    cur_txs.sort(key=lambda x: x["date"])

    total_exp = sum(t["amount"] for t in cur_txs)
    kazu_spent = sum(t["amount"] for t in cur_txs if t["payer"] == "かず")
    tama_spent = sum(t["amount"] for t in cur_txs if t["payer"] == "たま")

    kazu_target, tama_target = get_target_for_month(data, ym_str)
    kazu_rem = kazu_target - kazu_spent
    tama_rem = tama_target - tama_spent
    total_balance = calculate_total_account_balance(data)

    settle = data.get("settlements", {}).get(ym_str, {"kazu": False, "tama": False})
    k_status = "［入金済］" if settle.get("kazu", False) else "［未］"
    t_status = "［入金済］" if settle.get("tama", False) else "［未］"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">✨ 今月の総支出</div>
            <div class="metric-value" style="color:{TEXT_MAIN};">¥{total_exp:,}</div>
            <div class="metric-sub">&nbsp;</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div class="metric-card" style="border-color:{ACCENT_BLUE};">
            <div class="metric-title">💙 かずの精算 {k_status}</div>
            <div class="metric-value" style="color:#5B9BD5;">振込 ¥{kazu_rem:,}</div>
            <div class="metric-sub">立替 ¥{kazu_spent:,}（月額 ¥{kazu_target:,}）</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""
        <div class="metric-card" style="border-color:{ACCENT_PINK};">
            <div class="metric-title">💗 たまの精算 {t_status}</div>
            <div class="metric-value" style="color:#E07A96;">振込 ¥{tama_rem:,}</div>
            <div class="metric-sub">立替 ¥{tama_spent:,}（月額 ¥{tama_target:,}）</div>
        </div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""
        <div class="metric-card" style="border-color:{ACCENT_PURPLE};">
            <div class="metric-title">💜 家計口座の現在残高</div>
            <div class="metric-value" style="color:#967EC8;">¥{total_balance:,}</div>
            <div class="metric-sub">&nbsp;</div>
        </div>""", unsafe_allow_html=True)

    act0, act1, act2, act3 = st.columns(4)
    with act0:
        st.write("")
    with act1:
        new_k_paid = st.checkbox("かず 口座に入金完了", value=settle.get("kazu", False), key=f"chk_k_{ym_str}")
    with act2:
        new_t_paid = st.checkbox("たま 口座に入金完了", value=settle.get("tama", False), key=f"chk_t_{ym_str}")
    if new_k_paid != settle.get("kazu", False) or new_t_paid != settle.get("tama", False):
        data.setdefault("settlements", {})[ym_str] = {"kazu": new_k_paid, "tama": new_t_paid}
        save_data_to_sheets(data)
        st.rerun()

    with act3:
        if st.button("＋ 固定費を一括反映", use_container_width=True):
            rules = data.get("fixed_rules", [])
            if not rules:
                st.warning("固定費テンプレートが設定されていません。")
            else:
                for r in rules:
                    data.setdefault("transactions", []).append({
                        "id": str(uuid.uuid4())[:8],
                        "date": f"{ym_str}-01",
                        "payer": r.get("payer", "家計口座"),
                        "category": r.get("category", "家賃"),
                        "amount": int(r.get("amount", 0)),
                        "memo": f"[固定] {r.get('name')}"
                    })
                save_data_to_sheets(data)
                st.rerun()

    with st.expander("➕ 支出を新しく登録する", expanded=True):
        with st.form("add_tx_form", clear_on_submit=True):
            fc1, fc2, fc3, fc4, fc5 = st.columns([1.3, 1.1, 1.2, 1.2, 2.0])
            with fc1:
                in_date = st.date_input("日付", value=today)
            with fc2:
                in_payer = st.selectbox("支払元", ["たま", "かず", "家計口座"])
            with fc3:
                in_cat = st.selectbox("費目", list(CATEGORY_COLORS.keys()))
            with fc4:
                in_amount = st.number_input("金額 (円)", min_value=0, step=100, value=0)
            with fc5:
                in_memo = st.text_input("内容 / 店名", placeholder="例：スーパー買い物")

            submitted = st.form_submit_button("追加する ✨", type="primary", use_container_width=True)
            if submitted:
                if in_amount <= 0:
                    st.warning("金額には1円以上を入力してください。")
                else:
                    data.setdefault("transactions", []).append({
                        "id": str(uuid.uuid4())[:8],
                        "date": in_date.strftime("%Y-%m-%d"),
                        "payer": in_payer,
                        "category": in_cat,
                        "amount": int(in_amount),
                        "memo": in_memo.strip()
                    })
                    save_data_to_sheets(data)
                    st.rerun()

    st.subheader(f"🌟 {st.session_state.current_year}年{st.session_state.current_month}月の明細一覧")
    if not cur_txs:
        st.info("この月の明細はまだ登録されていません。")
    else:
        df = pd.DataFrame(cur_txs)
        df_disp = df[["date", "payer", "category", "amount", "memo"]].copy()
        df_disp.columns = ["日付", "支払元", "費目", "金額", "内容・店名"]
        df_disp["金額"] = df_disp["金額"].apply(lambda x: f"¥{x:,}")
        st.dataframe(df_disp, use_container_width=True, hide_index=True)

        with st.expander("✏️ 明細の編集・削除"):
            tx_options = {
                f"{t['date']} | {t['payer']} | {t['category']} | ¥{t['amount']:,} | {t['memo']}": t
                for t in cur_txs
            }
            selected_label = st.selectbox("編集・削除したい明細を選択", list(tx_options.keys()))
            target_tx = tx_options[selected_label]

            with st.form("edit_tx_form"):
                ec1, ec2, ec3, ec4, ec5 = st.columns([1.3, 1.1, 1.2, 1.2, 2.0])
                with ec1:
                    ed_date = st.date_input("日付", value=datetime.date.fromisoformat(target_tx["date"]))
                with ec2:
                    payers = ["たま", "かず", "家計口座"]
                    ed_payer = st.selectbox("支払元", payers, index=payers.index(target_tx["payer"]))
                with ec3:
                    cats = list(CATEGORY_COLORS.keys())
                    ed_cat = st.selectbox("費目", cats, index=cats.index(target_tx.get("category", "その他")))
                with ec4:
                    ed_amount = st.number_input("金額 (円)", min_value=0, step=100, value=int(target_tx["amount"]))
                with ec5:
                    ed_memo = st.text_input("内容 / 店名", value=target_tx["memo"])

                b_col1, b_col2 = st.columns(2)
                with b_col1:
                    update_btn = st.form_submit_button("内容を更新する", use_container_width=True)
                with b_col2:
                    delete_btn = st.form_submit_button("この明細を削除する", use_container_width=True)

                if update_btn:
                    target_tx["date"] = ed_date.strftime("%Y-%m-%d")
                    target_tx["payer"] = ed_payer
                    target_tx["category"] = ed_cat
                    target_tx["amount"] = int(ed_amount)
                    target_tx["memo"] = ed_memo.strip()
                    save_data_to_sheets(data)
                    st.rerun()

                if delete_btn:
                    data["transactions"] = [t for t in data["transactions"] if t["id"] != target_tx["id"]]
                    save_data_to_sheets(data)
                    st.rerun()

# =============================================================
# ② 分析・グラフ画面
# =============================================================
with tab_analytics:
    chart_mode = st.radio(
        "グラフの種類を選択",
        ["当月の内訳 (円グラフ)", "年間の総内訳 (円グラフ)", "月別費用の推移 (積み上げ棒グラフ)", "家計口座残高の推移 (折れ線グラフ)"],
        horizontal=True
    )

    fig, ax = plt.subplots(figsize=(9, 5), dpi=110)
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)

    if chart_mode in ("当月の内訳 (円グラフ)", "年間の総内訳 (円グラフ)"):
        is_month = (chart_mode == "当月の内訳 (円グラフ)")
        prefix = ym_str if is_month else f"{st.session_state.current_year}-"
        title_text = f"{st.session_state.current_year}年{st.session_state.current_month}月 費目別内訳" if is_month else f"{st.session_state.current_year}年 年間費目別内訳"

        cat_totals = {}
        for t in data.get("transactions", []):
            if t["date"].startswith(prefix):
                c = t.get("category", "その他")
                cat_totals[c] = cat_totals.get(c, 0) + t["amount"]

        if not cat_totals:
            st.info(f"{title_text}のデータはありません。")
            plt.close(fig)
        else:
            labels = list(cat_totals.keys())
            values = list(cat_totals.values())
            colors = [CATEGORY_COLORS.get(lbl, "#E6DCE0") for lbl in labels]

            wedges, texts, autotexts = ax.pie(
                values, labels=labels, autopct="%1.1f%%",
                startangle=140, colors=colors,
                textprops=dict(color=TEXT_MAIN, fontsize=11),
                wedgeprops=dict(width=0.55, edgecolor=BG_COLOR, linewidth=2)
            )
            for at in autotexts:
                at.set_fontsize(10)
                at.set_color("#FFFFFF")
                at.set_weight("bold")
            ax.set_title(title_text, fontsize=14, color=TEXT_MAIN, pad=12, fontweight="bold")
            st.pyplot(fig)

    elif chart_mode == "月別費用の推移 (積み上げ棒グラフ)":
        month_labels = [f"{m}月" for m in range(1, 13)]
        all_cats = list(CATEGORY_COLORS.keys())
        monthly_data = {c: [0]*12 for c in all_cats}
        has_any = False

        for t in data.get("transactions", []):
            if t["date"].startswith(str(st.session_state.current_year)):
                has_any = True
                m_idx = int(t["date"][5:7]) - 1
                c = t.get("category", "その他")
                if c in monthly_data:
                    monthly_data[c][m_idx] += t["amount"]

        if not has_any:
            st.info(f"{st.session_state.current_year}年のデータはまだありません。")
            plt.close(fig)
        else:
            bottom = [0] * 12
            for cat in all_cats:
                vals = monthly_data[cat]
                if sum(vals) > 0:
                    ax.bar(month_labels, vals, bottom=bottom, label=cat,
                           color=CATEGORY_COLORS.get(cat, "#E6DCE0"), width=0.6)
                    bottom = [b + v for b, v in zip(bottom, vals)]

            ax.set_title(f"{st.session_state.current_year}年 月別支出推移", fontsize=14, color=TEXT_MAIN, pad=12, fontweight="bold")
            ax.set_ylabel("支出金額 (円)", fontsize=10, color=TEXT_MAIN)
            ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9)
            ax.grid(axis="y", linestyle="--", alpha=0.4, color=ACCENT_PINK)
            fig.tight_layout()
            st.pyplot(fig)

    elif chart_mode == "家計口座残高の推移 (折れ線グラフ)":
        months_labels = [f"{m}月" for m in range(1, 13)]
        balances = []
        running_bal = data.get("initial_balance", 0)

        for ym, status in data.get("settlements", {}).items():
            if ym < f"{st.session_state.current_year}-01":
                kazu_t, tama_t = get_target_for_month(data, ym)
                k_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "かず")
                t_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "たま")
                if status.get("kazu", False): running_bal += (kazu_t - k_spent)
                if status.get("tama", False): running_bal += (tama_t - t_spent)

        for t in data.get("transactions", []):
            if t["date"] < f"{st.session_state.current_year}-01" and t["payer"] == "家計口座":
                running_bal -= t["amount"]

        for m in range(1, 13):
            ym = f"{st.session_state.current_year}-{m:02d}"
            status = data.get("settlements", {}).get(ym, {})
            kazu_t, tama_t = get_target_for_month(data, ym)

            k_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "かず")
            t_spent = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "たま")

            if status.get("kazu", False): running_bal += (kazu_t - k_spent)
            if status.get("tama", False): running_bal += (tama_t - t_spent)

            joint_m = sum(t["amount"] for t in data.get("transactions", []) if t["date"].startswith(ym) and t["payer"] == "家計口座")
            running_bal -= joint_m
            balances.append(running_bal)

        ax.plot(months_labels, balances, marker="o", color=ACCENT_BLUE, linewidth=2.5, markersize=7)
        ax.set_title(f"{st.session_state.current_year}年 家計口座残高の推移", fontsize=14, color=TEXT_MAIN, pad=12, fontweight="bold")
        ax.set_ylabel("口座残高 (円)", fontsize=10, color=TEXT_MAIN)
        ax.grid(True, linestyle="--", alpha=0.4, color=ACCENT_PURPLE)

        for x, y in zip(months_labels, balances):
            ax.annotate(f"¥{y:,}", (x, y), textcoords="offset points", xytext=(0, 8),
                        ha="center", fontsize=8.5, color=TEXT_MAIN)
        fig.tight_layout()
        st.pyplot(fig)

# =============================================================
# ③ 設定画面（行ごとの削除ボタン付き！）
# =============================================================
with tab_settings:
    st.subheader("① 家計口座のスタート時（初期）残高")
    sc1, sc2 = st.columns([2, 1])
    with sc1:
        new_init = st.number_input("アプリ利用開始時の口座残高 (円)", value=int(data.get("initial_balance", 0)), step=1000)
    with sc2:
        st.write("")
        st.write("")
        if st.button("初期残高を保存", use_container_width=True):
            data["initial_balance"] = int(new_init)
            save_data_to_sheets(data)
            st.success("初期残高を保存しました！")
            st.rerun()

    st.divider()

    # ---------------------------------------------------------
    # ② 毎月家に入れる金額の設定（行ごとの削除ボタン付き）
    # ---------------------------------------------------------
    st.subheader("② 毎月家に入れる金額の設定（期間履歴）")
    st.caption("※ 金額が変わる時は「いつから適用するか」を入力して保存すると、過去の月は当時の金額のまま保たれます。")

    with st.form("target_form"):
        tc1, tc2, tc3, tc4 = st.columns([1.2, 1.2, 1.2, 1.5])
        with tc1:
            in_ym = st.text_input("適用開始年月", value=ym_str)
        with tc2:
            in_k_tgt = st.number_input("かず設定額 (円)", min_value=0, step=1000, value=60000)
        with tc3:
            in_t_tgt = st.number_input("たま設定額 (円)", min_value=0, step=1000, value=60000)
        with tc4:
            st.write("")
            st.write("")
            save_tgt = st.form_submit_button("この年月から適用", type="primary", use_container_width=True)

        if save_tgt:
            settings = data.setdefault("base_settings", [])
            for s in settings:
                if s["start_ym"] == in_ym.strip():
                    s["kazu_target"] = int(in_k_tgt)
                    s["tama_target"] = int(in_t_tgt)
                    break
            else:
                settings.append({
                    "start_ym": in_ym.strip(),
                    "kazu_target": int(in_k_tgt),
                    "tama_target": int(in_t_tgt)
                })
            save_data_to_sheets(data)
            st.rerun()

    settings_sorted = sorted(data.get("base_settings", []), key=lambda x: x["start_ym"])
    if settings_sorted:
        st.markdown("**登録済みの設定一覧**")
        h1, h2, h3, h4 = st.columns([3.0, 2.0, 2.0, 1.2])
        h1.caption("適用期間")
        h2.caption("かず設定額")
        h3.caption("たま設定額")
        h4.caption("操作")

        for i, s in enumerate(settings_sorted):
            start = s["start_ym"]
            period = f"{start} 〜 {settings_sorted[i+1]['start_ym']} の前月" if i + 1 < len(settings_sorted) else f"{start} 〜 現在適用中"
            r1, r2, r3, r4 = st.columns([3.0, 2.0, 2.0, 1.2])
            with r1:
                st.markdown(f"<div class='setting-row-card'>{period}</div>", unsafe_allow_html=True)
            with r2:
                st.markdown(f"<div class='setting-row-card'>¥{s['kazu_target']:,}</div>", unsafe_allow_html=True)
            with r3:
                st.markdown(f"<div class='setting-row-card'>¥{s['tama_target']:,}</div>", unsafe_allow_html=True)
            with r4:
                if st.button("🗑️ 削除", key=f"del_base_{start}_{i}", use_container_width=True):
                    data["base_settings"] = [x for x in data.get("base_settings", []) if x["start_ym"] != start]
                    save_data_to_sheets(data)
                    st.rerun()

    st.divider()

    # ---------------------------------------------------------
    # ③ 固定費・家賃テンプレート（行ごとの削除ボタン付き）
    # ---------------------------------------------------------
    st.subheader("③ 固定費・家賃テンプレート")
    with st.form("fixed_form", clear_on_submit=True):
        fxc1, fxc2, fxc3, fxc4, fxc5 = st.columns([1.5, 1.2, 1.2, 1.2, 1.3])
        with fxc1:
            fx_name = st.text_input("項目名", placeholder="例：電気代")
        with fxc2:
            fx_amt = st.number_input("金額 (円)", min_value=0, step=500, value=0)
        with fxc3:
            fx_cat = st.selectbox("費目", list(CATEGORY_COLORS.keys()))
        with fxc4:
            fx_payer = st.selectbox("支払元", ["家計口座", "たま", "かず"])
        with fxc5:
            st.write("")
            st.write("")
            add_fx = st.form_submit_button("＋ 追加", type="primary", use_container_width=True)

        if add_fx and fx_name.strip():
            data.setdefault("fixed_rules", []).append({
                "name": fx_name.strip(),
                "amount": int(fx_amt),
                "category": fx_cat,
                "payer": fx_payer,
                "day": 1
            })
            save_data_to_sheets(data)
            st.rerun()

    fixed_rules = data.get("fixed_rules", [])
    if fixed_rules:
        st.markdown("**登録済みの固定費一覧**")
        fh1, fh2, fh3, fh4, fh5 = st.columns([2.2, 1.5, 1.5, 1.5, 1.2])
        fh1.caption("項目名")
        fh2.caption("金額")
        fh3.caption("費目")
        fh4.caption("支払元")
        fh5.caption("操作")

        for i, f in enumerate(fixed_rules):
            fr1, fr2, fr3, fr4, fr5 = st.columns([2.2, 1.5, 1.5, 1.5, 1.2])
            with fr1:
                st.markdown(f"<div class='setting-row-card'>{f['name']}</div>", unsafe_allow_html=True)
            with fr2:
                st.markdown(f"<div class='setting-row-card'>¥{int(f['amount']):,}</div>", unsafe_allow_html=True)
            with fr3:
                st.markdown(f"<div class='setting-row-card'>{f['category']}</div>", unsafe_allow_html=True)
            with fr4:
                st.markdown(f"<div class='setting-row-card'>{f['payer']}</div>", unsafe_allow_html=True)
            with fr5:
                if st.button("🗑️ 削除", key=f"del_fx_{i}", use_container_width=True):
                    data["fixed_rules"].pop(i)
                    save_data_to_sheets(data)
                    st.rerun()
