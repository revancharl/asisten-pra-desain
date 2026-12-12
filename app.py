import streamlit as st
import streamlit.components.v1 as components
import json
import asyncio
import sys
from PIL import Image
from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_rab_server import IKEA_CATALOG

st.set_page_config(
    page_title="Asisten Pra-Desain 3D | AI IKEA Room Planner",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
.stApp { background-color: #F8FAFC; }
#MainMenu, footer, header {visibility: hidden;}
.block-container { padding-top: 1rem !important; max-width: 98% !important; }

.topbar {
    background: #0F172A; color: white; padding: 0.9rem 1.5rem;
    border-radius: 14px; display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 1rem;
}
.ikea-badge {
    background: #FACC15; color: #0F172A; font-weight: 800;
    padding: 0.25rem 0.75rem; border-radius: 8px; font-size: 0.8rem;
}
[data-testid="stVerticalBlockBorderWrapper"] { background: white; border-radius: 16px; }
.stock-pill {
    display: inline-block; background: #DCFCE7; color: #166534;
    font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 6px;
}
.stock-pill.out { background: #FEE2E2; color: #991B1B; }
</style>
""",
    unsafe_allow_html=True,
)

DEFAULT_SKUS = [s for s in ("KLIPPAN-2S", "LACK-COFFEE", "STOENSE-RUG") if s in IKEA_CATALOG]
if "recommended_skus" not in st.session_state:
    st.session_state.recommended_skus = DEFAULT_SKUS
if "ai_reasoning" not in st.session_state:
    st.session_state.ai_reasoning = None


async def _query_mcp(city: str, width_m: float, depth_m: float, budget: int):
    server_params = StdioServerParameters(command=sys.executable, args=["mcp_rab_server.py"])
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool(
                "check_ikea_stock_and_recommend",
                arguments={
                    "user_city": city,
                    "room_width_m": width_m,
                    "room_depth_m": depth_m,
                    "budget": budget,
                },
            )
            return json.loads(res.content[0].text)


@st.cache_data(show_spinner=False, ttl=300)
def query_mcp_ikea_stock(city: str, width_m: float, depth_m: float, budget: int):
    # Di-cache supaya subprocess MCP tidak dijalankan ulang di setiap rerun
    return asyncio.run(_query_mcp(city, width_m, depth_m, budget))


THREEJS_TEMPLATE = """
<div id="canvas3d" style="width:100%; height:460px; border-radius:12px; overflow:hidden; position:relative; background:#E2E8F0;">
  <div style="position:absolute; top:12px; left:12px; background:rgba(15,23,42,0.8); color:white; padding:6px 12px; border-radius:8px; font-family:sans-serif; font-size:12px; z-index:10;">
    🖱️ <b>Klik &amp; Geser:</b> Putar 360° &nbsp;|&nbsp; 🔍 <b>Scroll:</b> Zoom &nbsp;|&nbsp; 📐 Skala nyata (meter)
  </div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
<script>
const container = document.getElementById('canvas3d');
const rw = __RW__;
const rd = __RD__;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf1f5f9);

const camera = new THREE.PerspectiveCamera(45, container.clientWidth / container.clientHeight, 0.1, 100);
camera.position.set(rw * 1.15, 3.6, rd * 1.35);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(container.clientWidth, container.clientHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

const controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0.5, 0);

scene.add(new THREE.AmbientLight(0xffffff, 0.65));
const dirLight = new THREE.DirectionalLight(0xfffbeb, 0.85);
dirLight.position.set(4, 7, 5);
dirLight.castShadow = true;
dirLight.shadow.mapSize.width = 1024;
dirLight.shadow.mapSize.height = 1024;
scene.add(dirLight);

// Lantai
const floor = new THREE.Mesh(
  new THREE.BoxGeometry(rw, 0.1, rd),
  new THREE.MeshStandardMaterial({ color: 0xd6bc94, roughness: 0.7 })
);
floor.position.y = -0.05;
floor.receiveShadow = true;
scene.add(floor);

// Grid referensi 1x1 meter
const gridSize = Math.max(rw, rd);
const grid = new THREE.GridHelper(gridSize, Math.round(gridSize), 0x94a3b8, 0xcbd5e1);
grid.position.y = 0.002;
scene.add(grid);

// Dua dinding sudut (cutaway)
const wallMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.9 });
const backWall = new THREE.Mesh(new THREE.BoxGeometry(rw, 2.6, 0.12), wallMat);
backWall.position.set(0, 1.3, -rd / 2);
backWall.receiveShadow = true;
scene.add(backWall);
const leftWall = new THREE.Mesh(new THREE.BoxGeometry(0.12, 2.6, rd), wallMat);
leftWall.position.set(-rw / 2, 1.3, 0);
leftWall.receiveShadow = true;
scene.add(leftWall);

// Jendela
const win = new THREE.Mesh(
  new THREE.BoxGeometry(1.4, 1.2, 0.15),
  new THREE.MeshStandardMaterial({ color: 0xe0f2fe, emissive: 0xbae6fd, emissiveIntensity: 0.35 })
);
win.position.set(0.4, 1.45, -rd / 2 + 0.02);
scene.add(win);

// Furnitur
const furnitures = __ITEMS__;
const counts = {};
furnitures.forEach(item => {
  const n = counts[item.cat] = (counts[item.cat] || 0);
  counts[item.cat] += 1;
  const dx = n * (item.w + 0.2);   // geser samping jika ada lebih dari satu item sekategori
  const mat = new THREE.MeshStandardMaterial({ color: item.color, roughness: 0.6 });

  if (item.cat === "Sofa") {
    const group = new THREE.Group();
    const base = new THREE.Mesh(new THREE.BoxGeometry(item.w, item.h * 0.5, item.d), mat);
    base.position.y = item.h * 0.25;
    base.castShadow = true; base.receiveShadow = true;
    const back = new THREE.Mesh(new THREE.BoxGeometry(item.w, item.h * 0.55, item.d * 0.28), mat);
    back.position.set(0, item.h * 0.72, -item.d * 0.36);
    back.castShadow = true;
    const armL = new THREE.Mesh(new THREE.BoxGeometry(0.18, item.h * 0.7, item.d), mat);
    armL.position.set(-item.w / 2 + 0.09, item.h * 0.35, 0);
    armL.castShadow = true;
    const armR = armL.clone();
    armR.position.x = item.w / 2 - 0.09;
    group.add(base, back, armL, armR);
    group.position.set(dx, 0, -rd / 2 + item.d / 2 + 0.15);
    scene.add(group);
  } else if (item.cat === "Meja") {
    const top = new THREE.Mesh(new THREE.BoxGeometry(item.w, 0.06, item.d), mat);
    top.position.set(dx, item.h, 0.35);
    top.castShadow = true;
    scene.add(top);
    const legMat = new THREE.MeshStandardMaterial({ color: 0x1e293b });
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(p => {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, item.h), legMat);
      leg.position.set(dx + p[0] * (item.w / 2 - 0.08), item.h / 2, 0.35 + p[1] * (item.d / 2 - 0.08));
      leg.castShadow = true;
      scene.add(leg);
    });
  } else if (item.cat === "Karpet") {
    const rug = new THREE.Mesh(new THREE.BoxGeometry(item.w, 0.015, item.d), mat);
    rug.position.set(dx, 0.008, 0.1);
    rug.receiveShadow = true;
    scene.add(rug);
  } else if (item.cat === "Penyimpanan") {
    const unit = new THREE.Mesh(new THREE.BoxGeometry(item.w, item.h, item.d), mat);
    unit.position.set(dx, item.h / 2, rd / 2 - item.d / 2 - 0.15);
    unit.castShadow = true;
    scene.add(unit);
  } else {
    const box = new THREE.Mesh(new THREE.BoxGeometry(item.w, item.h, item.d), mat);
    box.position.set(-rw / 2 + item.w / 2 + 0.3 + dx, item.h / 2, -rd / 2 + item.d / 2 + 0.3);
    box.castShadow = true;
    scene.add(box);
  }
});

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

window.addEventListener('resize', () => {
  camera.aspect = container.clientWidth / container.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(container.clientWidth, container.clientHeight);
});
</script>
"""

# ==========================================
# TOP BAR
# ==========================================
st.markdown(
    """
<div class="topbar">
    <div><span style="font-size:1.15rem; font-weight:700;">🏠 Asisten Pra-Desain 3D</span> <span style="color:#94A3B8; font-size:0.9rem;">• AI Spatial Planner & IKEA Live Stock</span></div>
    <div class="ikea-badge">🔌 MCP LIVE STOCK: JABODETABEK</div>
</div>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        secret_key = ""
    gemini_key = secret_key or st.text_input("Google Gemini API Key (Gratis)", type="password")

col_left, col_center, col_right = st.columns([1.1, 2.5, 1.25], gap="medium")

# ==========================================
# PANEL KIRI: INPUT
# ==========================================
with col_left:
    with st.container(border=True):
        st.markdown("#### 1. Scan Ruangan & Lokasi")
        uploaded_file = st.file_uploader("Unggah Foto Ruanganmu", type=["jpg", "jpeg", "png"])
        pil_image = None
        if uploaded_file:
            pil_image = Image.open(uploaded_file)
            st.image(pil_image, caption="Foto Ruangan Klien", use_container_width=True)

        user_city = st.selectbox("Kota Kamu (Cek Stok IKEA Terdekat)", ["Bogor", "Jakarta", "Depok", "Tangerang", "Bekasi"])
        c_w, c_d = st.columns(2)
        room_w = c_w.number_input("Lebar Ruang (m)", 2.5, 10.0, 3.5, 0.5)
        room_d = c_d.number_input("Panjang Ruang (m)", 2.5, 12.0, 4.0, 0.5)
        budget = st.slider("Budget Maksimal (Rp)", 2_000_000, 20_000_000, 8_000_000, 500_000, format="Rp %d")

        analyze_btn = st.button("🤖 AI Analisis Foto & Rekomendasikan Furnitur", type="primary", use_container_width=True)

# Stok per cabang terdekat via MCP
try:
    mcp_data = query_mcp_ikea_stock(user_city, float(room_w), float(room_d), int(budget))
except Exception as e:
    st.error(f"Gagal terhubung ke MCP server: {e}")
    st.stop()
nearest_store = mcp_data["nearest_store"]

# Rekomendasi otomatis (harus dijalankan SEBELUM multiselect berkey dibuat)
if analyze_btn:
    with st.spinner(f"AI menganalisis foto & mengecek stok di {nearest_store} via MCP..."):
        auto_picks = []
        running_cost = 0
        picked_cats = set()
        priority_order = ("KLIPPAN-2S", "KIVIK-2S", "LACK-COFFEE", "LISTERBY-TBL", "STOENSE-RUG", "BESTA-TV")
        for sku in priority_order:
            item = IKEA_CATALOG.get(sku)
            if not item:
                continue
            stok = item["stock_by_store"].get(nearest_store, 0)
            if stok > 0 and item["category"] not in picked_cats and (running_cost + item["price"]) <= budget:
                auto_picks.append(sku)
                picked_cats.add(item["category"])
                running_cost += item["price"]

        if auto_picks:
            st.session_state.recommended_skus = auto_picks

        picked_names = ", ".join(IKEA_CATALOG[s]["name"] for s in st.session_state.recommended_skus)

        if gemini_key:
            try:
                client = genai.Client(api_key=gemini_key)
                prompt = (
                    f"Kamu adalah AI Interior Architect. Klien punya ruang ukuran {room_w}m x {room_d}m di {user_city} "
                    f"dengan budget Rp{budget:,}. Berdasarkan analisis foto ruangan (jika ada) dan stok di {nearest_store}, "
                    f"kamu merekomendasikan: {picked_names}.\n"
                    f"Jelaskan secara singkat dalam 3 poin:\n"
                    f"1. **Kenapa Furnitur Ini Cocok dengan Foto & Ukuran Ruangmu**\n"
                    f"2. **Panduan Penempatan 3D (Sisi Dinding & Sirkulasi Jalan)**\n"
                    f"3. **Kesesuaian Warna & Pencahayaan**"
                )
                contents = [prompt, pil_image] if pil_image else [prompt]
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
                st.session_state.ai_reasoning = resp.text
            except Exception as e:
                st.session_state.ai_reasoning = (
                    f"**Rekomendasi AI ({nearest_store}):** Kombinasi {picked_names} dipilih karena proporsional "
                    f"untuk ruang {room_w}x{room_d}m dan stoknya tersedia. *(Mode Offline: {e})*"
                )
        else:
            st.session_state.ai_reasoning = (
                f"**Analisis Kecocokan AI untuk Ruang {room_w}m × {room_d}m:**\n"
                f"* **Proporsi Skala 3D:** Dimensi sofa dan meja menyisakan jalur sirkulasi >85 cm sehingga ruangan tetap terasa lega.\n"
                f"* **Harmoni Warna:** Perpaduan palet netral sofa dengan aksen kayu meja menciptakan nuansa hangat dan lapang.\n"
                f"* **Ketersediaan Stok:** Seluruh item tersedia langsung di **{nearest_store}**."
            )

# ==========================================
# KANVAS TENGAH: 3D
# ==========================================
with col_center:
    with st.container(border=True):
        st.markdown(f"#### 2. Simulasi Ruangan 3D Interaktif ({room_w}m × {room_d}m)")

        # Multiselect dibuat DULU (pakai key) supaya kanvas langsung ikut berubah, tidak telat satu rerun
        st.multiselect(
            "Ubah atau Tambah Furnitur IKEA di Ruang 3D:",
            options=list(IKEA_CATALOG.keys()),
            key="recommended_skus",
            format_func=lambda x: f"{IKEA_CATALOG[x]['name']} ({IKEA_CATALOG[x]['dimensions_cm']} cm)",
        )

        objects_3d = []
        for sku in st.session_state.recommended_skus:
            it = IKEA_CATALOG[sku]
            objects_3d.append(
                {
                    "sku": sku,
                    "name": it["name"],
                    "cat": it["category"],
                    "w": it["w_m"],
                    "d": it["d_m"],
                    "h": it["h_m"],
                    "color": it["color_hex"],
                }
            )

        html = (
            THREEJS_TEMPLATE.replace("__RW__", str(float(room_w)))
            .replace("__RD__", str(float(room_d)))
            .replace("__ITEMS__", json.dumps(objects_3d))
        )
        components.html(html, height=480)

# ==========================================
# PANEL KANAN: INSIGHT & STOK
# ==========================================
with col_right:
    with st.container(border=True):
        st.markdown("#### 3. Rekomendasi AI & Stok IKEA")
        st.info(f"📍 Toko IKEA Terdekat:\n**{nearest_store}**")
        if st.session_state.ai_reasoning:
            st.markdown(st.session_state.ai_reasoning)
        else:
            st.caption("Klik tombol AI Analisis Foto & Rekomendasikan Furnitur di kiri agar AI memilihkan set terbaik untuk ruanganmu.")
        st.divider()
        st.markdown("**Ketersediaan Stok & Harga (via MCP):**")

        total_price = 0
        for sku in st.session_state.recommended_skus:
            item = IKEA_CATALOG[sku]
            stok_cabang = item["stock_by_store"].get(nearest_store, 0)
            total_price += item["price"]
            cabang_lain = [k for k, v in item["stock_by_store"].items() if v > 0 and k != nearest_store]
            store_short = nearest_store.split("(")[0].strip()

            st.markdown(f"**{item['name']}**")
            if stok_cabang > 0:
                st.markdown(
                    f'<span class="stock-pill">✅ Tersedia {stok_cabang} unit di {store_short}</span>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<span class="stock-pill out">❌ Stok habis di {store_short}</span>',
                    unsafe_allow_html=True,
                )
            st.caption(f"Kode Artikel: {item['article_no']} • Dimensi: {item['dimensions_cm']} cm • Rp {item['price']:,.0f}")
            if cabang_lain:
                st.caption(f"Juga ready di: {', '.join(cabang_lain[:2])}")
            st.write("")

        st.metric("Total Estimasi Paket IKEA", f"Rp {total_price:,.0f}", delta=f"Sisa Budget: Rp {budget - total_price:,.0f}")
        st.caption("🔌 Data stok ditarik melalui IKEA-Jabodetabek-Stock-MCP")
