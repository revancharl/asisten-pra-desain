import streamlit as st
import pandas as pd
import json
import asyncio
import sys
from PIL import Image
from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

st.set_page_config(page_title="Asisten Pra-Desain", layout="wide")

if "project_data" not in st.session_state:
    st.session_state.project_data = None
if "hitl_status" not in st.session_state:
    st.session_state.hitl_status = "BELUM_ADA_PROYEK"

st.title("🏗️ Asisten Pra-Desain")
st.caption("Estimasi Desain & Biaya Renovasi Jabodetabek — End-to-End MCP Agent AI + Human-in-the-Loop")

with st.sidebar:
    st.header("⚙️ Konfigurasi AI & MCP")
    gemini_key = st.secrets.get("GEMINI_API_KEY", "") or st.text_input("Google Gemini API Key (Gratis)", type="password")
    st.success("🔌 **Status Arsitektur:** Terhubung via Protokol MCP (`StdioClient` ↔ `MCPServer`)")

async def run_mcp_budget_agent(region: str, budget: int, work_items: list):
    server_params = StdioServerParameters(
        command=sys.executable,
        args=list(("mcp_rab_server.py",)),
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            mcp_tools = await session.list_tools()
            tool_names = list((t.name for t in mcp_tools.tools))

            tier = "Standard"
            mcp_result = await session.call_tool(
                "calculate_total_rab",
                arguments={"region": region, "tier": tier, "items": work_items}
            )
            rab_data = json.loads(mcp_result.content[0].text)

            if rab_data.get("grand_total", 0) > budget:
                tier = "Ekonomis"
                mcp_result = await session.call_tool(
                    "calculate_total_rab",
                    arguments={"region": region, "tier": tier, "items": work_items}
                )
                rab_data = json.loads(mcp_result.content[0].text)

            rab_data["mcp_tools_detected"] = tool_names
            return rab_data

tab_klien, tab_arsitek = st.tabs(("👤 1. Tampilan Klien (Pengajuan)", "👷 2. Portal Mitra Arsitek (HITL)"))

with tab_klien:
    col1, col2 = st.columns((1, 1.2))
    
    with col1:
        st.subheader("Detail Ruangan & Anggaran")
        uploaded_file = st.file_uploader("Unggah Foto Ruangan Eksisting", type=("jpg", "jpeg", "png"))
        image = None
        if uploaded_file:
            image = Image.open(uploaded_file)
            st.image(image, caption="Foto Ruangan Klien", use_container_width=True)
            
        region = st.selectbox("Lokasi Proyek (Jabodetabek)", ("Bogor", "Jakarta", "Depok", "Tangerang", "Bekasi"))
        room_type = st.selectbox("Jenis Ruangan", ("Kamar Kos (3x4 m)", "Kamar Tidur Utama (4x4 m)", "Ruang Kafe / Ritel Mikro (5x6 m)"))
        style = st.selectbox("Gaya Desain Diinginkan", ("Minimalis Modern", "Japandi Warm", "Industrial Hemat"))
        budget = st.slider("Batas Anggaran Maksimal (Rp)", min_value=5000000, max_value=50000000, value=15000000, step=1000000, format="Rp %d")
        
        submit_btn = st.button("🚀 Analisis Foto & Hitung RAB via MCP", type="primary", use_container_width=True)

    with col2:
        st.subheader("Hasil Pemrosesan AI Agent + MCP")
        if submit_btn:
            with st.spinner("1/3 Spatial Agent menganalisis ruangan..."):
                if "3x4" in room_type:
                    luas_lantai, luas_dinding, titik_lampu, luas_aksen = 12.0, 32.0, 2, 4.0
                elif "4x4" in room_type:
                    luas_lantai, luas_dinding, titik_lampu, luas_aksen = 16.0, 38.0, 4, 6.0
                else:
                    luas_lantai, luas_dinding, titik_lampu, luas_aksen = 30.0, 52.0, 6, 8.0

                work_items = list((
                    {"work_code": "PEK-CAT-DINDING", "volume": luas_dinding},
                    {"work_code": "PEK-LNT-VINYL", "volume": luas_lantai},
                    {"work_code": "PEK-PLF-GYPSUM", "volume": luas_lantai},
                    {"work_code": "PEK-LST-LAMPU", "volume": titik_lampu},
                    {"work_code": "PEK-PRT-KISI", "volume": luas_aksen},
                ))

                if gemini_key:
                    try:
                        client = genai.Client(api_key=gemini_key)
                        prompt = (
                            f"Kamu adalah Spatial Concept Agent arsitek interior. Analisis ruangan {room_type} "
                            f"di {region} dengan gaya {style} dan budget maksimal Rp{budget:,}. "
                            f"Jika ada foto terlampir, sesuaikan saran dengan kondisi di foto tersebut. "
                            f"Berikan 3 poin rekomendasi singkat (Dinding, Lantai, Pencahayaan). Jangan sebut harga."
                        )
                        contents = list((prompt, image)) if image else list((prompt,))
                        response = client.models.generate_content(
                            model="gemini-2.5-flash",
                            contents=contents
                        )
                        concept_text = response.text
                    except Exception as e:
                        concept_text = f"**Rekomendasi Konsep ({style}):** Penataan optimal untuk {room_type}. *(Fallback: {e})*"
                else:
                    concept_text = (
                        f"**Rekomendasi Konsep ({style}):**\n"
                        f"- **Zonasi & Dinding:** Cat warna terang (luas ±{luas_dinding} m²) dipadukan aksen WPC Wood Panel ({luas_aksen} m²).\n"
                        f"- **Lantai:** Pemasangan lantai SPC/Vinyl motif kayu ({luas_lantai} m²).\n"
                        f"- **Pencahayaan:** Plafon gypsum rata dengan {titik_lampu} titik downlight LED warm-white."
                    )

            with st.spinner(f"2/3 Budget Agent berkomunikasi dengan MCP Server ({region})..."):
                rab_json = asyncio.run(run_mcp_budget_agent(region, budget, work_items))

                st.session_state.project_data = {
                    "region": region,
                    "room_type": room_type,
                    "style": style,
                    "budget": budget,
                    "concept": concept_text,
                    "rab": rab_json
                }
                st.session_state.hitl_status = "MENUNGGU_VALIDASI_ARSITEK"

        if st.session_state.project_data:
            data = st.session_state.project_data
            rab = data.get("rab")
            
            if st.session_state.hitl_status == "MENUNGGU_VALIDASI_ARSITEK":
                st.warning("⏳ **Status: Menunggu Validasi Mitra Arsitek (HITL)** — Sedang ditinjau arsitek lokal sebelum final.")
            else:
                st.success("✅ **Status: Terverifikasi oleh Mitra Arsitek!** Dokumen siap digunakan.")

            st.caption(f"🛠️ MCP Tools aktif yang dipanggil sesi ini: `{', '.join(rab.get('mcp_tools_detected', list()))}`")
            st.markdown(data.get("concept"))
            st.divider()
            st.markdown(f"**Rincian RAB Lokal ({data.get('region')} — Tier {rab.get('tier')}):**")
            
            df = pd.DataFrame(rab.get("items"))
            df_display = df.loc[:, ("work_name", "volume", "unit", "unit_price", "total_price")].copy()
            df_display.columns = list(("Uraian Pekerjaan", "Vol", "Sat", "Harga Satuan (Rp)", "Total (Rp)"))
            st.dataframe(df_display, use_container_width=True, hide_index=True)

            m1, m2, m3 = st.columns(3)
            m1.metric("Subtotal Pekerjaan", f"Rp {rab.get('subtotal'):,.0f}")
            m2.metric("Kontingensi (10%)", f"Rp {rab.get('contingency_10_percent'):,.0f}")
            m3.metric("Total Estimasi RAB", f"Rp {rab.get('grand_total'):,.0f}", delta=f"Sisa Budget: Rp {data.get('budget') - rab.get('grand_total'):,.0f}")

with tab_arsitek:
    st.subheader("👷 Dasbor Kurasi & Validasi Arsitek (Human-in-the-Loop)")
    if not st.session_state.project_data:
        st.info("Belum ada pengajuan masuk dari klien. Silakan buat pengajuan di Tab 1 terlebih dahulu.")
    else:
        data = st.session_state.project_data
        rab = data.get("rab")
        st.write(f"**Proyek Masuk:** {data.get('room_type')} | **Lokasi:** {data.get('region')} | **Budget Klien:** Rp {data.get('budget'):,.0f}")

        edited_items = list()
        for idx, item in enumerate(rab.get("items")):
            c1, c2, c3 = st.columns((3, 1, 1))
            c1.text(f"{item.get('work_code')} - {item.get('work_name')}")
            new_vol = c2.number_input(f"Volume ({item.get('unit')})", value=float(item.get("volume")), min_value=0.0, step=1.0, key=f"vol_{idx}")
            c3.text(f"Rp {item.get('unit_price'):,.0f}/{item.get('unit')}")
            edited_items.append({"work_code": item.get("work_code"), "volume": new_vol})

        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("🔄 Hitung Ulang via MCP Server", use_container_width=True):
            updated_rab = asyncio.run(run_mcp_budget_agent(data.get("region"), data.get("budget"), edited_items))
            st.session_state.project_data["rab"] = updated_rab
            st.rerun()

        if col_btn2.button("✅ Setujui & Kirim ke Klien (Approve HITL)", type="primary", use_container_width=True):
            st.session_state.hitl_status = "DISETUJUI_ARSITEK"
            st.success("Dokumen berhasil diverifikasi! Silakan cek perubahan status di Tab Klien.")
            st.rerun()
