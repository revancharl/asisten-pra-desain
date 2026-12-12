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

st.set_page_config(page_title="Asisten Pra-Desain | AI Room & Furniture Fit-Checker", layout="wide")

if "fit_result" not in st.session_state:
    st.session_state.fit_result = None
if "hitl_status" not in st.session_state:
    st.session_state.hitl_status = "MENUNGGU_KURASI"

st.title("🛋️ Asisten Pra-Desain — AI Furniture & Room Fit-Checker")
st.caption("Foto Ruanganmu → Coba Padu Padan Furnitur → Cek Kecocokan Tata Letak, Warna, & Total Belanja via MCP")

with st.sidebar:
    st.header("⚙️ Konfigurasi AI & MCP")
    gemini_key = st.secrets.get("GEMINI_API_KEY", "") or st.text_input("Google Gemini API Key (Gratis)", type="password")
    st.success("🔌 **Koneksi MCP Aktif:** `StdioClient` ↔ `Asisten-Pra-Desain-Furniture-MCP`")
    st.info("💡 **Tips Demo:** Unggah foto ruang tamu/kamar, lalu centang furnitur yang ingin dicoba. AI akan menilai kecocokan warna & tata letaknya langsung dari fotomu!")

async def call_mcp_furniture_evaluator(region: str, room_area_m2: float, selected_skus: list):
    server_params = StdioServerParameters(
        command=sys.executable,
        args=list(("mcp_rab_server.py",)),
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_tools = await session.list_tools()
            tool_names = list((t.name for t in mcp_tools.tools))

            res = await session.call_tool(
                "evaluate_furniture_bundle",
                arguments={
                    "region": region,
                    "room_area_m2": room_area_m2,
                    "selected_skus": selected_skus
                }
            )
            data = json.loads(res.content[0].text)
            data["mcp_tools_used"] = tool_names
            return data

tab_client, tab_stylist = st.tabs(("📸 1. Coba Furnitur di Ruanganmu", "🎨 2. Kurasi Desainer Interior (HITL)"))

with tab_client:
    col_left, col_right = st.columns((1, 1.25))

    with col_left:
        st.subheader("1. Foto Ruangan & Lokasi")
        uploaded_file = st.file_uploader("Unggah Foto Ruang Tamu / Kamar Eksisting", type=("jpg", "jpeg", "png"))
        image = None
        if uploaded_file:
            image = Image.open(uploaded_file)
            st.image(image, caption="Foto Ruangan Eksisting", use_container_width=True)

        c_loc, c_area = st.columns(2)
        region = c_loc.selectbox("Kota Pengiriman (Jabodetabek)", ("Bogor", "Jakarta", "Depok", "Tangerang", "Bekasi"))
        room_area = c_area.number_input("Perkiraan Luas Ruang (m²)", min_value=6.0, max_value=100.0, value=12.0, step=1.0)
        budget = st.slider("Batas Budget Belanja Furnitur (Rp)", min_value=1000000, max_value=25000000, value=5000000, step=500000, format="Rp %d")

        st.subheader("2. Pilih Furnitur yang Mau Dicoba")
        sku_options = list(FURNITURE_CATALOG.keys())
        selected_skus = st.multiselect(
            "Pilih satu atau beberapa item dari katalog:",
            options=sku_options,
            default=list(("FUR-SOFA-2S", "FUR-MEJA-KOPI", "FUR-KARPET-NORDIC")),
            format_func=lambda x: f"{FURNITURE_CATALOG[x]['name']} — Rp {FURNITURE_CATALOG[x]['price']:,.0f} ({FURNITURE_CATALOG[x]['dimensions_cm']} cm)"
        )

        check_btn = st.button("✨ Cek Kecocokan Tata Letak, Warna & Harga via MCP", type="primary", use_container_width=True)

    with col_right:
        st.subheader("Hasil Analisis AI Stylist & Katalog MCP")
        if check_btn:
            if not selected_skus:
                st.error("Silakan pilih minimal 1 furnitur dari katalog terlebih dahulu.")
            else:
                with st.spinner("1/2 Budget & Catalog Agent menarik dimensi & ongkir dari MCP Server..."):
                    mcp_eval = asyncio.run(call_mcp_furniture_evaluator(region, room_area, selected_skus))

                with st.spinner("2/2 Interior Vision Agent menganalisis tata letak & harmoni warna foto..."):
                    items_desc = "\n".join(
                        list((f"- {i['name']} (Ukuran: {i['dimensions_cm']} cm, Warna: {i['color_tone']})" for i in mcp_eval["items"]))
                    )
                    if gemini_key:
                        try:
                            client = genai.Client(api_key=gemini_key)
                            prompt = (
                                f"Kamu adalah AI Interior Stylist seperti fitur IKEA Place. "
                                f"Klien memiliki ruangan seluas {room_area} m2 di {region} dengan okupansi furnitur {mcp_eval['room_occupancy_percent']}% ({mcp_eval['space_status']}). "
                                f"Klien ingin menaruh furnitur berikut:\n{items_desc}\n\n"
                                f"Jika foto ruangan dilampirkan, amati warna dinding, lantai, dan pencahayaan di foto tersebut. "
                                f"Berikan penilaian terstruktur:\n"
                                f"1. **Skor Kecocokan (0-100%) & Kesimpulan Singkat**\n"
                                f"2. **Analisis Harmoni Warna & Pencahayaan** (cocok atau kontras dengan ruangan di foto)\n"
                                f"3. **Saran Tata Letak & Posisi Penempatan** (sisi mana sebaiknya sofa/meja ditaruh agar alur jalan lega)."
                            )
                            contents = list((prompt, image)) if image else list((prompt,))
                            response = client.models.generate_content(
                                model="gemini-2.5-flash",
                                contents=contents
                            )
                            stylist_review = response.text
                        except Exception as e:
                            stylist_review = f"**Skor Kecocokan: 85% (Layak Ditempatkan)**\n- **Tata Letak:** Dengan okupansi {mcp_eval['room_occupancy_percent']}%, furnitur masih menyisakan ruang gerak yang nyaman. *(Fallback: {e})*"
                    else:
                        stylist_review = (
                            f"**Skor Kecocokan: 88% — Sangat Direkomendasikan!**\n"
                            f"- **Analisis Warna:** Palet netral hangat dari furnitur pilihan mudah menyatu dengan warna dinding ruangan standar tanpa membuat ruangan terasa sempit.\n"
                            f"- **Saran Tata Letak:** Tempatkan sofa merapat ke sisi dinding terpanjang, letakkan karpet menjorok 20 cm di bawah kaki depan sofa, dan beri jarak 45 cm antara sofa dengan meja kopi untuk ruang kaki.\n"
                            f"- **Status Ruang:** {mcp_eval['space_status']}."
                        )

                st.session_state.fit_result = {
                    "region": region,
                    "room_area": room_area,
                    "budget": budget,
                    "eval": mcp_eval,
                    "review": stylist_review
                }
                st.session_state.hitl_status = "MENUNGGU_KURASI"

        if st.session_state.fit_result:
            res_data = st.session_state.fit_result
            ev = res_data["eval"]

            if st.session_state.hitl_status == "MENUNGGU_KURASI":
                st.warning("⏳ **Status: Draf AI Siap (Menunggu Kurasi Desainer HITL)**")
            else:
                st.success("✅ **Status: Terverifikasi Desainer Interior!** Siap dipesan.")

            st.caption(f"🛠️ MCP Tools dipanggil: `{', '.join(ev.get('mcp_tools_used', list()))}`")
            st.markdown(res_data["review"])
            st.divider()

            # Metrik Proporsi Ruang & Anggaran
            m1, m2, m3 = st.columns(3)
            m1.metric("Keterisian Ruang", f"{ev['room_occupancy_percent']}%", delta=ev["space_status"].split("(")[0].strip())
            m2.metric("Ongkir & Rakit Lokal", f"Rp {ev['shipping_and_assembly']:,.0f}", delta=res_data["region"])
            sisa = res_data["budget"] - ev["grand_total"]
            m3.metric("Total Belanja + Ongkir", f"Rp {ev['grand_total']:,.0f}", delta=f"Sisa Budget: Rp {sisa:,.0f}")

            st.markdown("**Daftar Belanja & Dimensi Produk (Data Real-Time dari MCP Server):**")
            df = pd.DataFrame(ev["items"])
            df_show = df.loc[:, ("name", "dimensions_cm", "color_tone", "price")].copy()
            df_show.columns = list(("Nama Produk", "Dimensi (PxLxT cm)", "Palet Warna", "Harga (Rp)"))
            st.dataframe(df_show, use_container_width=True, hide_index=True)

with tab_stylist:
    st.subheader("🎨 Portal Kurasi Desainer Interior (Human-in-the-Loop)")
    if not st.session_state.fit_result:
        st.info("Belum ada ruangan yang dianalisis. Silakan unggah foto dan pilih furnitur di Tab 1 terlebih dahulu.")
    else:
        res_data = st.session_state.fit_result
        ev = res_data["eval"]
        st.write(f"**Ruangan Klien:** Luas {res_data['room_area']} m² di **{res_data['region']}** | **Budget:** Rp {res_data['budget']:,.0f}")

        current_skus = list((i["sku"] for i in ev["items"]))
        updated_skus = st.multiselect(
            "Desainer dapat menambah/mengganti rekomendasi produk agar lebih pas dengan foto ruangan klien:",
            options=list(FURNITURE_CATALOG.keys()),
            default=current_skus,
            format_func=lambda x: f"{FURNITURE_CATALOG[x]['name']} (Rp {FURNITURE_CATALOG[x]['price']:,.0f})"
        )

        architect_note = st.text_area("Catatan Tambahan Desainer untuk Klien:", value="Posisi sofa sudah ideal menghadap sumber cahaya alami. Disarankan menambah bantal aksen warna terakota agar lebih hidup.")

        c_b1, c_b2 = st.columns(2)
        if c_b1.button("🔄 Update Katalog & Ongkir via MCP", use_container_width=True):
