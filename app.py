import streamlit as st
import pandas as pd
import numpy as np
import datetime as dt
import os
from pathlib import Path
import pydeck as pdk
import random

st.set_page_config(page_title="Medical Tourism Prototype", layout="wide")

DATA_DIR = Path("data")
DEPT_CSV = DATA_DIR / "Departments.csv"
CLINIC_CSV = DATA_DIR / "Clinics.csv"
PROC_CSV = DATA_DIR / "Procedures.csv"
SLOT_CSV = DATA_DIR / "TimeSlots.csv"

# -----------------------------
# Utilities
# -----------------------------
def ensure_demo_data():
    """Generate demo datasets if CSVs are missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if all(p.exists() for p in [DEPT_CSV, CLINIC_CSV, PROC_CSV, SLOT_CSV]):
        return

    # Departments (10)
    departments = [
        ("derm","피부과","🧴"),
        ("oph","안과","👁️"),
        ("dent","치과","🦷"),
        ("ortho","정형외과","🦴"),
        ("neuro","신경외과","🧠"),
        ("plast","성형외과","💉"),
        ("im","내과","🫀"),
        ("obgyn","산부인과","🤰"),
        ("ent","이비인후과","👂"),
        ("gs","일반외과","🩺"),
    ]
    pd.DataFrame(departments, columns=["id","name","icon"]).to_csv(DEPT_CSV, index=False)

    # Cluster centers (to make "nearby" clinics show on same map)
    clusters = {
        "derm": (37.503, 127.025),    # Gangnam
        "oph": (37.498, 127.027),     # Seocho
        "dent": (37.561, 126.985),    # Jung-gu
        "ortho": (37.582, 127.001),   # Jongno/Seongbuk
        "neuro": (37.566, 126.978),   # City Hall
        "plast": (37.519, 127.034),   # Sinsa/Apgjeong
        "im": (37.540, 127.070),      # Gwangjin
        "obgyn": (37.554, 126.936),   # Mapo
        "ent": (35.179, 129.075),     # Busan
        "gs": (35.157, 129.059),      # Busan Suyeong
    }
    def jitter(lat, lng, scale=0.01):
        return lat + random.uniform(-scale, scale), lng + random.uniform(-scale, scale)

    clinic_brands = {
        "derm": ["오라클피부과","쁘띠앤피부과","더맑은피부과","라이트스킨","루미에","더스킨하우스","바이오더마클리닉","클린더마","얼라이브","뉴페이스"],
        "oph": ["누네안과","아이케어안과","서울비전","라이트아이","클리어뷰","프라임아이","새빛안과","밝은안과","아이웰","하이비전"],
        "dent": ["미소치과","굿플랜치과","스마일라인","화이트치과","서울덴탈","더치과","웰케어치과","프라임치과","더스마일","라이트덴트"],
        "ortho": ["조인트정형외과","밸런스정형외과","서울정형외과","바른정형외과","프라임정형","휴먼정형","더케어정형","스탠스정형","뉴무브","운동정형"],
        "neuro": ["브레인신경외과","뉴로케어","서울신경외과","프리시전뉴로","스마트뉴로","세이프뉴로","프라임뉴로","라이트뉴로","뉴로스캔","뉴로라인"],
        "plast": ["뷰티라인성형외과","프라임성형외과","더라인성형","라이트성형","드림성형","리앤리성형","더페이스성형","메디뷰성형","얼굴성형","휴먼성형"],
        "im": ["웰메딕내과","서울내과","프라임내과","라이트메디","굿헬스","하이케어내과","메디유","뉴헬스","케어웰","서울케어"],
        "obgyn": ["맘앤원산부인과","프라우산부인과","휴먼산부인과","아이미래","라이트맘","케어맘","웰맘","맘스케어","바른산부인과","프라임산부인과"],
        "ent": ["하늘이비인후과","숨이비인후과","서울이비인후과","소리이비인후과","콧숨클리닉","뉴보이스","밸런스ENT","클리어ENT","웰보이스","프라임ENT"],
        "gs": ["서울외과","프라임외과","라이트외과","웰케어외과","바른외과","휴먼외과","메디라인외과","뉴케어외과","스마트외과","정성외과"],
    }
    regions = ["강남","서초","마포","용산","성수","잠실","종로","홍대","송파","여의도"]

    # Clinics (10 per department)
    clinic_rows = []
    for dep_id, dep_name, _ in departments:
        lat0, lng0 = clusters[dep_id]
        for i, brand in enumerate(clinic_brands[dep_id], start=1):
            lat, lng = jitter(lat0, lng0, scale=0.01)
            region = regions[(i-1) % len(regions)]
            clid = f"{dep_id}_{i:02d}"
            name = f"{brand} {region}"
            if dep_id in ["ent","gs"]:
                address = f"대한민국 부산광역시 {i}동"
            else:
                address = f"대한민국 서울특별시 {region}"
            phone = f"02-{random.randint(100,999)}-{random.randint(1000,9999)}"
            clinic_rows.append((clid, name, dep_id, round(lat,6), round(lng,6), address, phone))
    pd.DataFrame(clinic_rows, columns=["id","name","department_id","lat","lng","address","phone"]).to_csv(CLINIC_CSV, index=False)

    # Procedures (2 per clinic, include "인모드 리프팅" for derm)
    proc_templates = {
        "derm": [("인모드 리프팅","₩550,000~",30), ("레이저 토닝","₩300,000~",20)],
        "oph": [("라식 상담","₩0(상담)",15), ("백내장 검사","₩80,000~",25)],
        "dent": [("치아 스케일링","₩60,000~",20), ("라미네이트 상담","₩0(상담)",20)],
        "ortho": [("어깨 초음파","₩90,000~",20), ("무릎 MRI(외부연계)","₩0(안내)",10)],
        "neuro": [("두통 클리닉 상담","₩0(상담)",15), ("목 디스크 진료","₩40,000~",20)],
        "plast": [("상담(코/눈)","₩0(상담)",20), ("눈밑지방재배치 상담","₩0(상담)",20)],
        "im": [("건강검진 상담","₩0(상담)",15), ("위대장내시경 상담","₩0(상담)",15)],
        "obgyn": [("산전검사 상담","₩0(상담)",15), ("난임 상담","₩0(상담)",20)],
        "ent": [("코막힘 진료","₩30,000~",15), ("보이스케어 상담","₩0(상담)",15)],
        "gs": [("갑상선 결절 상담","₩0(상담)",15), ("탈장 진료","₩40,000~",20)],
    }
    clinics_df = pd.read_csv(CLINIC_CSV)
    proc_rows = []
    for _, r in clinics_df.iterrows():
        for idx, (pname, price, dur) in enumerate(proc_templates[r["department_id"]], start=1):
            pid = f"{r['id']}_p{idx}"
            proc_rows.append((pid, r["id"], pname, price, dur))
    pd.DataFrame(proc_rows, columns=["id","clinic_id","name","price_note","duration_min"]).to_csv(PROC_CSV, index=False)

    # TimeSlots (next 4 days × 4 times, ~66% available)
    today = dt.date.today()
    dates = [today + dt.timedelta(days=i) for i in [2,3,4,5]]
    times = ["10:00","11:00","14:00","16:00"]
    random.seed(42)
    procs_df = pd.read_csv(PROC_CSV)
    ts_rows = []
    ts_counter = 1
    for _, pr in procs_df.iterrows():
        for d in dates:
            for t in times:
                avail = random.choice([True, False, True])  # 2/3 chance
                ts_rows.append((f"ts{ts_counter}", pr["clinic_id"], pr["id"], d.isoformat(), t, "TRUE" if avail else "FALSE"))
                ts_counter += 1
    pd.DataFrame(ts_rows, columns=["id","clinic_id","procedure_id","date","time","is_available"]).to_csv(SLOT_CSV, index=False)

def load_data():
    ensure_demo_data()
    df_dept = pd.read_csv(DEPT_CSV, dtype=str)
    df_clin = pd.read_csv(CLINIC_CSV, dtype={"lat":float, "lng":float})
    df_proc = pd.read_csv(PROC_CSV, dtype=str)
    df_slot = pd.read_csv(SLOT_CSV, dtype=str)
    # Normalize booleans/dates
    df_slot["is_available"] = df_slot["is_available"].astype(str).str.upper().eq("TRUE")
    return df_dept, df_clin, df_proc, df_slot

def get_department_id_by_name(df_dept, name):
    row = df_dept[df_dept["name"] == name]
    if row.empty:
        return None
    return row.iloc[0]["id"]

def deck_map(df, selected_id=None):
    # Add color: selected clinic in one color, others in another
    df = df.copy()
    df["color_r"] = np.where(df["id"] == selected_id, 200, 0)
    df["color_g"] = np.where(df["id"] == selected_id, 30, 122)
    df["color_b"] = np.where(df["id"] == selected_id, 30, 255)
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position='[lng, lat]',
        get_radius=70,
        pickable=True,
        get_fill_color='[color_r, color_g, color_b, 200]',
    )
    view_state = pdk.ViewState(
        latitude=float(df["lat"].mean()),
        longitude=float(df["lng"].mean()),
        zoom=12
    )
    tooltip = {"text": "{name}\n{address}"}
    return pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip)

# -----------------------------
# UI
# -----------------------------
df_dept, df_clin, df_proc, df_slot = load_data()

st.title("의료관광 프로토타입 (Streamlit)")

# Sidebar — Department selection
dept_names = df_dept["name"].tolist()
dept = st.sidebar.selectbox("진료과목 선택", dept_names, index=0)
dept_id = get_department_id_by_name(df_dept, dept)

# Clinics filtered by department
clinics = df_clin[df_clin["department_id"] == dept_id].reset_index(drop=True)

col_left, col_right = st.columns([1,1], gap="large")

with col_left:
    st.subheader(f"병원 목록 — {dept}")
    # Display as radio for single selection
    clinic_labels = [f"{row['name']} · {row['address']} · {row['phone']}" for _, row in clinics.iterrows()]
    if "clinic_index" not in st.session_state:
        st.session_state.clinic_index = 0
    clinic_index = st.radio(
        "병원 선택",
        options=list(range(len(clinic_labels))),
        format_func=lambda i: clinic_labels[i],
        index=st.session_state.clinic_index
    )
    st.session_state.clinic_index = clinic_index

with col_right:
    st.subheader("지도")
    selected_clinic_id = clinics.iloc[clinic_index]["id"]
    st.pydeck_chart(deck_map(clinics, selected_id=selected_clinic_id))

# Clinic Detail
sel_clinic = clinics.iloc[clinic_index]
st.markdown("---")
st.header(f"병원 상세: {sel_clinic['name']}")
st.write(f"주소: {sel_clinic['address']}  |  전화: {sel_clinic['phone']}")

# Procedures for this clinic
clinic_procs = df_proc[df_proc["clinic_id"] == sel_clinic["id"]].reset_index(drop=True)
proc_names = [f"{r['name']} ({r['price_note']}, {r['duration_min']}분)" for _, r in clinic_procs.iterrows()]
if "proc_index" not in st.session_state:
    st.session_state.proc_index = 0

st.subheader("시술 선택")
proc_index = st.selectbox(
    "시술",
    options=list(range(len(proc_names))),
    format_func=lambda i: proc_names[i],
    index=st.session_state.proc_index
)
st.session_state.proc_index = proc_index

sel_proc = clinic_procs.iloc[proc_index]

# Date selection based on available slots
st.subheader("예약 날짜/시간")
slots_for_proc = df_slot[df_slot["procedure_id"] == sel_proc["id"]].copy()
if slots_for_proc.empty:
    st.info("예약 가능한 날짜/시간 정보가 없습니다.")
else:
    # Unique dates
    available_dates = sorted(slots_for_proc["date"].unique().tolist())
    # Default selected date = first
    default_date = dt.date.fromisoformat(available_dates[0])
    date_pick = st.date_input("날짜 선택", value=default_date, min_value=default_date)

    date_str = date_pick.isoformat()
    day_slots = slots_for_proc[slots_for_proc["date"] == date_str].sort_values("time")

    # Show time buttons (enabled/disabled like Naver)
    times = day_slots["time"].tolist()
    avail_flags = day_slots["is_available"].tolist()

    time_cols = st.columns(4)
    chosen_time = None
    for i, (t, ok) in enumerate(zip(times, avail_flags)):
        with time_cols[i % 4]:
            if st.button(t, disabled=not ok, key=f"timebtn_{t}"):
                chosen_time = t

    if chosen_time:
        st.success(f"선택됨: {date_str} {chosen_time}")
        st.session_state["chosen_datetime"] = (date_str, chosen_time, sel_clinic["id"], sel_proc["id"])
    else:
        # Keep previous selection if exists
        pass

# Fake booking + Alipay
st.markdown("---")
st.subheader("예약/결제")
col_a, col_b = st.columns(2)
with col_a:
    if st.button("예약하기(가짜)"):
        st.info("프로토타입입니다. 실제 예약은 연결되어 있지 않습니다.")
with col_b:
    if st.button("알리페이로 결제(가짜)"):
        if "chosen_datetime" in st.session_state:
            d, t, cid, pid = st.session_state["chosen_datetime"]
            st.success(f"결제 완료(가짜): {d} {t} / Clinic={cid} / Procedure={pid}")
        else:
            st.warning("먼저 날짜와 시간(활성 슬롯)을 선택하세요.")

st.caption("※ 이 앱은 데모/프로토타입용입니다. 실제 결제·예약 API는 연결되어 있지 않습니다.")
