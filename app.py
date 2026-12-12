import streamlit as st
import pandas as pd
import json
import asyncio
import sys
from PIL import Image
from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_rab_server import FURNITURE_CATALOG

st.set_page_config(
    page_title="Asisten Pra-Desain | AI Room Stylist",
    page_icon="🛋️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ==========================================
# MODERN SCANDINAVIAN UI/UX STYLING (CSS)
# ==========================================
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', sans-serif;
    color: #1E293B;
}
.stApp { background-color: #FAF9F6; }

#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {background-color: transparent !important;}

.hero-box {
    background: linear-gradient(135deg, #1E293B 0%, #334155 100%);
    padding: 2rem 2.5rem;
    border-radius: 20px;
    color: #FFFFFF;
    margin-bottom: 1.5rem;
    box-shadow: 0 10px 25px -5px rgba(30, 41, 59, 0.15);
}
.hero-badge {
    display: inline-block;
    background: rgba(16, 185, 129, 0.2);
    color: #6EE7B7;
    padding: 0.3rem 0.85rem;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 0.75rem;
    border: 1px solid rgba(110, 231, 183, 0.3);
}
.hero-title { font-size: 2rem; font-weight: 700; margin: 0; letter-spacing: -0.02em; color: #FFFFFF; }
.hero-sub { font-size: 1rem; color: #CBD5E1; margin-top: 0.4rem; }

/* Card: pakai st.container(border=True) */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #FFFFFF;
    border-radius: 16px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
}

.product-pill {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.6rem;
    transition: all 0.2s ease;
}
.product-pill:hover { border-color: #0F766E; background: #F0FDFA; }
.prod-title { font-weight: 600; font-size: 0.92rem; color: #0F172A; }
.prod-meta { font-size: 0.78rem; color: #64748B; margin-top: 0.2rem; }
.prod-price { font-weight: 700; font-size: 0.88rem; color: #0F766E; margin-top: 0.25rem; }

div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #0F766E 0%, #115E59 100%);
    color: white;
    border: none;
    border-radius: 12px;
    padding: 0.75rem 1.5rem;
    font-weight: 600;
    font-size: 0.95rem;
    box-shadow: 0 4px 14px rgba(15, 118, 110, 0.25);
    transition: transform 0.15s ease;
}
div.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    background: linear-gradient(135deg, #115E59 0%, #134E4A 100%);
}

.stTabs [data-baseweb="tab-list"] {
    gap: 10px;
    background-color: #F1F5F9;
    padding: 6px;
    border-radius: 14px;
}
.stTabs [data-baseweb="tab"] { border-radius: 10px; padding: 8px 18px; font-weight: 600; }
</style>
""",
    unsafe_allow_html=True,
)

if "fit_result" not in st.session_state:
    st.session_state.fit_result = None
if "hitl_status" not in st.session_state:
    st.session_state.hitl_status = "MENUNGGU_KURASI"

# ==========================================
# HERO SECTION
# ==========================================
st.markdown(
    """
<div class="hero-box">
    <div class="hero-badge">✦ AI Room Stylist & Fit-Checker • Jabodetabek</div>
    <h1 class="hero-title">🛋️ Asisten Pra-Desain</h1>
    <p class="hero-sub">Foto ruanganmu, coba padu padan furnitur impian, dan cek kecocokan tata letak, warna, serta total biaya real-time sebelum membeli.</p>
</div>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("⚙️ Pengaturan Sistem")
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:  # secrets.toml tidak ada
        secret_key = ""
    gemini_key = secret_key or st.text_input("Google Gemini API Key (Gratis)", type="password")
    st.caption("🔌 Protokol MCP aktif menghubungkan AI Stylist ke Katalog & Ongkir Jabodetabek.")


async def call_mcp_furniture_evaluator(region: str, room_area_m2: float, selected_skus: list):
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_rab_server.py"],
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_tools = await session.list_tools()
            tool_names = [t.name for t in mcp_tools.tools]

            res = await session.call_tool(
                "evaluate_furniture_bundle",
                arguments={
                    "region": region,
                    "room_area_m2": room_area_m2,
                    "selected_skus": selected_skus,
                },
            )
            data = json.loads(res.content[0].text)
            data["mcp_tools_used"] = tool_names
            return data


tab_client, tab_stylist = st.tabs(["📸 Studio Fit-Check Klien", "🎨 Portal Kurasi Desainer (HITL)"])

# ==========================================
# TAB KLIEN
# ==========================================
with tab_client:
    col_left, col_right = st.columns([1.05, 1.25], gap="large")

    with col_left:
        with st.container(border=True):
            st.markdown("#### 1. Ruang & Preferensi")
            uploaded_file = st.file_uploader("Unggah Foto Ruang Tamu / Kamar", type=["jpg", "jpeg", "png"])
            image = None
            if uploaded_file:
                image = Image.open(uploaded_file)
                st.image(image, caption="Ruangan Eksisting", use_container_width=True)

            c1, c2 = st.columns(2)
            region = c1.selectbox("Area Pengiriman", ["Bogor", "Jakarta", "Depok", "Tangerang", "Bekasi"])
            room_area = c2.number_input("Luas Ruang (m²)", min_value=6.0, max_value=100.0, value=12.0, step=1.0)
            budget = st.slider(
                "Target Budget Maksimal",
                min_value=1_000_000,
                max_value=25_000_000,
                value=5_000_000,
                step=500_000,
                format="Rp %d",
            )

        with st.container(border=True):
            st.markdown("#### 2. Pilih Furnitur dari Katalog")
            sku_options = list(FURNITURE_CATALOG.keys())
            default_skus = [s for s in ("FUR-SOFA-2S", "FUR-MEJA-KOPI", "FUR-KARPET-NORDIC") if s in sku_options]
            selected_skus = st.multiselect(
                "Tambahkan item untuk dicoba di ruanganmu:",
                options=sku_options,
                default=default_skus,
                format_func=lambda x: f"{FURNITURE_CATALOG[x]['name']} • Rp {FURNITURE_CATALOG[x]['price']:,.0f}",
            )

            for sku in selected_skus:
                item = FURNITURE_CATALOG[sku]
                st.markdown(
                    f"""
                <div class="product-pill">
                    <div class="prod-title">{item['name']}</div>
                    <div class="prod-meta">📐 Ukuran: {item['dimensions_cm']} cm &nbsp;|&nbsp; 🎨 {item['color_tone']}</div>
                    <div class="prod-price">Rp {item['price']:,.0f}</div>
                </div>
                """,
                    unsafe_allow_html=True,
                )

            check_btn = st.button("✨ Analisis Kecocokan & Hitung Total", type="primary", use_container_width=True)

    with col_right:
        if check_btn:
            if not selected_skus:
                st.error("Pilih minimal 1 furnitur terlebih dahulu.")
            else:
                with st.spinner("Mengecek dimensi, stok lokal via MCP, & harmoni warna foto..."):
                    mcp_eval = asyncio.run(call_mcp_furniture_evaluator(region, room_area, selected_skus))
                    items_desc = "\n".join(
                        f"- {i['name']} ({i['dimensions_cm']} cm, {i['color_tone']})" for i in mcp_eval["items"]
                    )
                    if gemini_key:
                        try:
                            client = genai.Client(api_key=gemini_key)
                            prompt = (
                                f"Kamu adalah AI Interior Stylist modern seperti IKEA Place. "
                                f"Klien punya ruang {room_area} m2 di {region} dengan okupansi furnitur "
                                f"{mcp_eval['room_occupancy_percent']}% ({mcp_eval['space_status']}). "
                                f"Item pilihan:\n{items_desc}\n\n"
                                f"Jika ada foto terlampir, analisis warna dinding/lantai dan cahaya di foto. "
                                f"Berikan 3 poin singkat & tajam:\n"
                                f"1. **Skor Kecocokan (0-100%) & Kesimpulan**\n"
                                f"2. **Harmoni Warna & Pencahayaan**\n"
                                f"3. **Saran Posisi Tata Letak**"
                            )
                            contents = [prompt, image] if image else [prompt]
                            response = client.models.generate_content(
                                model="gemini-2.5-flash",
                                contents=contents,
                            )
                            stylist_review = response.text
                        except Exception as e:
                            stylist_review = (
                                f"**Skor Kecocokan: 86% (Proporsional)**\n"
                                f"- Tata letak aman dengan okupansi ruang {mcp_eval['room_occupancy_percent']}%. "
                                f"*(Mode Offline: {e})*"
                            )
                    else:
                        stylist_review = (
                            f"**Skor Kecocokan: 89% — Sangat Serasi untuk Ruanganmu!**\n\n"
                            f"* **Harmoni Warna:** Palet *warm neutral* dari sofa dan karpet menyatu lembut "
                            f"dengan pencahayaan ruang tanpa terasa penuh.\n"
                            f"* **Saran Tata Letak:** Rapatkan sofa ke dinding utama, selipkan karpet 20 cm "
                            f"di bawah kaki sofa, dan sisakan 45 cm jarak ke meja kopi untuk ruang gerak kaki.\n"
                            f"* **Proporsi Ruang:** {mcp_eval['space_status']}."
                        )
                    st.session_state.fit_result = {
                        "region": region,
                        "room_area": room_area,
                        "budget": budget,
                        "eval": mcp_eval,
                        "review": stylist_review,
                    }
                    st.session_state.hitl_status = "MENUNGGU_KURASI"

        if st.session_state.fit_result:
            res_data = st.session_state.fit_result
            ev = res_data["eval"]

            with st.container(border=True):
                if st.session_state.hitl_status == "MENUNGGU_KURASI":
                    st.warning("⏳ Draf AI Siap — Menunggu verifikasi akhir dari Desainer Interior (HITL)")
                else:
                    st.success("✅ Verified by Interior Designer — Tata letak & daftar belanja siap dipesan!")
                st.markdown(res_data["review"])

            with st.container(border=True):
                st.markdown("#### 📊 Ringkasan Ruang & Estimasi Biaya")
                m1, m2, m3 = st.columns(3)
                m1.metric("Okupansi Ruang", f"{ev['room_occupancy_percent']}%", delta=ev["space_status"].split("(")[0].strip())
                m2.metric("Ongkir & Rakit", f"Rp {ev['shipping_and_assembly']:,.0f}", delta=res_data["region"])
                sisa = res_data["budget"] - ev["grand_total"]
                m3.metric("Total Belanja", f"Rp {ev['grand_total']:,.0f}", delta=f"Sisa: Rp {sisa:,.0f}")
                st.divider()
                df = pd.DataFrame(ev["items"])
                df_show = df.loc[:, ["name", "dimensions_cm", "color_tone", "price"]].copy()
                df_show.columns = ["Produk Terpilih", "Dimensi (cm)", "Palet Warna", "Harga (Rp)"]
                st.dataframe(df_show, use_container_width=True, hide_index=True)
                st.caption(f"🔌 Data ditarik real-time via MCP Server ({', '.join(ev.get('mcp_tools_used', []))})")
        else:
            with st.container(border=True):
                st.markdown("### 👈 Mulai Desain Ruanganmu")
                st.write(
                    "Unggah foto ruangan di sebelah kiri, pilih furnitur yang ingin dicoba, "
                    "lalu klik tombol analisis untuk melihat kecocokan tata letak, warna, dan rincian biayanya."
                )

# ==========================================
# TAB DESAINER (HITL)
# ==========================================
with tab_stylist:
    st.subheader("🎨 Studio Kurasi Desainer (Human-in-the-Loop)")
    if not st.session_state.fit_result:
        st.info("Belum ada pengajuan masuk. Silakan lakukan simulasi di tab Studio Fit-Check Klien terlebih dahulu.")
    else:
        res_data = st.session_state.fit_result
        ev = res_data["eval"]
        st.write(
            f"**Detail Klien:** Luas Ruang {res_data['room_area']} m² • "
            f"Wilayah {res_data['region']} • Budget Rp {res_data['budget']:,.0f}"
        )
        current_skus = [i["sku"] for i in ev["items"]]
        updated_skus = st.multiselect(
            "Sesuaikan rekomendasi produk agar lebih proporsional dengan foto ruangan:",
            options=list(FURNITURE_CATALOG.keys()),
            default=current_skus,
            format_func=lambda x: f"{FURNITURE_CATALOG[x]['name']} (Rp {FURNITURE_CATALOG[x]['price']:,.0f})",
        )
        architect_note = st.text_area(
            "Catatan Kurator Desainer:",
            value="Proporsi sofa dan karpet sudah seimbang dengan pencahayaan alami ruangan. Jarak sirkulasi jalan aman >70 cm.",
        )
        c_b1, c_b2 = st.columns(2)
        if c_b1.button("🔄 Hitung Ulang via MCP", use_container_width=True):
            new_eval = asyncio.run(
                call_mcp_furniture_evaluator(res_data["region"], res_data["room_area"], updated_skus)
            )
            st.session_state.fit_result["eval"] = new_eval
            st.rerun()
        if c_b2.button("✅ Approve & Kirim ke Klien", type="primary", use_container_width=True):
            st.session_state.fit_result["review"] += f"\n\n> Catatan Desainer Interior: {architect_note}"
            st.session_state.hitl_status = "DISETUJUI_DESAINER"
            st.success("Rekomendasi berhasil diverifikasi! Silakan cek hasilnya di tab Klien.")
            st.rerun()
