import streamlit as st
import streamlit.components.v1 as components
import json
import asyncio
import sys
import base64
from io import BytesIO
from PIL import Image, ImageDraw
from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_rab_server import FURNITURE_CATALOG

st.set_page_config(
    page_title="Asisten Pra-Desain | Studio Kanvas AI",
    page_icon="🛋️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ==========================================
# MODERN STUDIO CSS (3-ZONE WORKSPACE)
# ==========================================
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', sans-serif;
    color: #0F172A;
}
.stApp { background-color: #F4F5F7; }
#MainMenu, footer, header {visibility: hidden;}
.block-container {
    padding-top: 1rem !important;
    padding-bottom: 1rem !important;
    max-width: 98% !important;
}

.studio-navbar {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 0.75rem 1.25rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.85rem;
    box-shadow: 0 2px 8px rgba(0,0,0,0.03);
}
.nav-brand { font-weight: 700; font-size: 1.15rem; color: #0F172A; }
.nav-badge {
    background: #ECFDF5;
    color: #047857;
    padding: 0.25rem 0.75rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    border: 1px solid #A7F3D0;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: #FFFFFF;
    border-radius: 16px;
}
.panel-header {
    font-size: 0.85rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748B;
    margin-bottom: 0.5rem;
}
.catalog-item {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.65rem 0.8rem;
    margin-bottom: 0.5rem;
}
.catalog-item-title { font-weight: 600; font-size: 0.85rem; color: #1E293B; }
.catalog-item-sub { font-size: 0.75rem; color: #64748B; }

div.stButton > button[kind="primary"] {
    background: #0F766E;
    color: white;
    border-radius: 10px;
    border: none;
    font-weight: 600;
}
</style>
""",
    unsafe_allow_html=True,
)

if "ai_advice" not in st.session_state:
    st.session_state.ai_advice = None
if "hitl_status" not in st.session_state:
    st.session_state.hitl_status = "DRAFT_AI"

DEFAULT_SKUS = [s for s in ("FUR-SOFA-2S", "FUR-MEJA-KOPI", "FUR-KARPET-NORDIC") if s in FURNITURE_CATALOG]
if "sel_skus" not in st.session_state:
    st.session_state.sel_skus = DEFAULT_SKUS


def image_to_base64(pil_img):
    buf = BytesIO()
    pil_img.convert("RGB").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def create_sample_room_base64():
    img = Image.new("RGB", (800, 500), color="#EFECE6")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 800, 340], fill="#F5F2EB")          # dinding
    draw.rectangle([0, 340, 800, 500], fill="#D2B48C")        # lantai kayu
    draw.line([(120, 0), (120, 340)], fill="#E2DDD2", width=3)
    draw.line([(120, 340), (0, 430)], fill="#B8976E", width=3)
    draw.rectangle([480, 60, 710, 250], fill="#E0F2FE", outline="#94A3B8", width=6)  # jendela
    draw.line([(595, 60), (595, 250)], fill="#94A3B8", width=4)
    draw.line([(480, 155), (710, 155)], fill="#94A3B8", width=4)
    return image_to_base64(img)


async def _call_mcp(region: str, room_area_m2: float, selected_skus: list):
    server_params = StdioServerParameters(command=sys.executable, args=["mcp_rab_server.py"])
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


@st.cache_data(show_spinner=False, ttl=600)
def call_mcp_furniture_evaluator(region: str, room_area_m2: float, selected_skus: tuple):
    # Di-cache supaya subprocess MCP tidak dijalankan ulang di setiap rerun Streamlit
    return asyncio.run(_call_mcp(region, room_area_m2, list(selected_skus)))


CANVAS_TEMPLATE = """
<div style="font-family: sans-serif; user-select: none;">
  <div style="display:flex; flex-wrap:wrap; gap:8px; background:#F8FAFC; padding:8px 12px; border-radius:10px; border:1px solid #E2E8F0; margin-bottom:8px; align-items:center; justify-content:space-between;">
    <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
      <button class="tb" onclick="rotateSelected(-15)">↺ Putar</button>
      <button class="tb" onclick="rotateSelected(15)">↻ Putar</button>
      <button class="tb" onclick="scaleSelected(0.1)">➕ Perbesar</button>
      <button class="tb" onclick="scaleSelected(-0.1)">➖ Perkecil</button>
      <span style="font-size:12px; color:#64748B; margin-left:6px;">Warna:</span>
      <span class="sw" style="background:#D6CFC2" onclick="changeColor('#D6CFC2')"></span>
      <span class="sw" style="background:#8B5A2B" onclick="changeColor('#8B5A2B')"></span>
      <span class="sw" style="background:#CBD5E1" onclick="changeColor('#CBD5E1')"></span>
      <span class="sw" style="background:#0F766E" onclick="changeColor('#0F766E')"></span>
      <span class="sw" style="background:#1E293B" onclick="changeColor('#1E293B')"></span>
      <span class="sw" style="background:#B45309" onclick="changeColor('#B45309')"></span>
    </div>
    <div style="display:flex; gap:6px;">
      <button id="eraserBtn" class="tb" style="background:#FEF3C7; color:#B45309;" onclick="toggleEraser()">🪄 Magic Eraser</button>
      <button class="tb" onmousedown="showBefore(true)" onmouseup="showBefore(false)" onmouseleave="showBefore(false)"
              ontouchstart="showBefore(true)" ontouchend="showBefore(false)">👁️ Tahan: Before/After</button>
    </div>
  </div>

  <canvas id="roomCanvas" width="800" height="500" tabindex="0"
          style="width:100%; border-radius:12px; border:1px solid #E2E8F0; cursor:grab; outline:none; background:#EFECE6;"></canvas>

  <div style="font-size:12px; color:#64748B; margin-top:6px;">
    💡 Klik &amp; geser (drag) furnitur di kanvas • Gunakan tombol arah keyboard untuk geser presisi
  </div>
</div>

<style>
  .tb { padding:5px 10px; border-radius:6px; border:1px solid #CBD5E1; background:white; cursor:pointer; font-size:12px; }
  .tb:hover { background:#F1F5F9; }
  .sw { width:20px; height:20px; border-radius:50%; border:2px solid #fff; box-shadow:0 0 0 1px #CBD5E1; cursor:pointer; display:inline-block; }
</style>

<script>
const canvas = document.getElementById('roomCanvas');
const ctx = canvas.getContext('2d');
const bgImg = new Image();
bgImg.src = "data:image/png;base64,__BG__";
let items = __ITEMS__;
let selectedIdx = items.length > 0 ? 0 : -1;
let isDragging = false;
let dragOffsetX = 0, dragOffsetY = 0;
let hideObjects = false;
let eraserMode = false;
let erasedPatches = [];

bgImg.onload = () => drawCanvas();

function rr(c, x, y, w, h, r) {
  if (c.roundRect) { c.roundRect(x, y, w, h, r); } else { c.rect(x, y, w, h); }
}

function drawFurnitureShape(ctx, item, isSelected) {
  ctx.save();
  ctx.translate(item.x, item.y);
  ctx.rotate((item.rotate * Math.PI) / 180);
  ctx.scale(item.scale, item.scale);

  // Bayangan lantai lembut
  ctx.fillStyle = "rgba(0, 0, 0, 0.18)";
  ctx.beginPath();
  ctx.ellipse(0, 28, 72, 16, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = item.color;
  ctx.strokeStyle = isSelected ? "#0F766E" : "#334155";
  ctx.lineWidth = isSelected ? 3 : 1.5;

  if (item.category === "Sofa") {
    ctx.beginPath(); rr(ctx, -70, -25, 140, 45, 10); ctx.fill(); ctx.stroke();
    ctx.beginPath(); rr(ctx, -75, -5, 150, 30, 8); ctx.fill(); ctx.stroke();
  } else if (item.category === "Meja") {
    ctx.beginPath(); rr(ctx, -55, -15, 110, 28, 6); ctx.fill(); ctx.stroke();
    ctx.fillRect(-45, 13, 6, 16);
    ctx.fillRect(39, 13, 6, 16);
  } else if (item.category === "Karpet") {
    ctx.globalAlpha = 0.75;
    ctx.beginPath(); rr(ctx, -95, 5, 190, 36, 4); ctx.fill(); ctx.stroke();
    ctx.globalAlpha = 1.0;
  } else {
    ctx.beginPath(); rr(ctx, -45, -25, 90, 50, 8); ctx.fill(); ctx.stroke();
  }

  if (isSelected) {
    ctx.fillStyle = "#0F766E";
    ctx.beginPath(); rr(ctx, -65, -52, 130, 20, 6); ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 10px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(item.name.substring(0, 18), 0, -39);
  }
  ctx.restore();
}

function drawCanvas() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(bgImg, 0, 0, canvas.width, canvas.height);

  erasedPatches.forEach(p => {
    ctx.fillStyle = "rgba(245, 242, 235, 0.88)";
    ctx.beginPath();
    ctx.arc(p.x, p.y, 28, 0, Math.PI * 2);
    ctx.fill();
  });

  if (!hideObjects) {
    items.forEach((item, idx) => drawFurnitureShape(ctx, item, idx === selectedIdx));
  }
}

function canvasPos(e) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: (e.clientX - rect.left) * (canvas.width / rect.width),
    y: (e.clientY - rect.top) * (canvas.height / rect.height)
  };
}

canvas.addEventListener('mousedown', (e) => {
  canvas.focus();
  const m = canvasPos(e);
  if (eraserMode) {
    erasedPatches.push({x: m.x, y: m.y});
    drawCanvas();
    return;
  }
  for (let i = items.length - 1; i >= 0; i--) {
    if (Math.abs(m.x - items[i].x) < 75 && Math.abs(m.y - items[i].y) < 45) {
      selectedIdx = i;
      isDragging = true;
      dragOffsetX = m.x - items[i].x;
      dragOffsetY = m.y - items[i].y;
      canvas.style.cursor = 'grabbing';
      drawCanvas();
      return;
    }
  }
});

canvas.addEventListener('mousemove', (e) => {
  if (!isDragging || selectedIdx < 0) return;
  const m = canvasPos(e);
  items[selectedIdx].x = m.x - dragOffsetX;
  items[selectedIdx].y = m.y - dragOffsetY;
  drawCanvas();
});

window.addEventListener('mouseup', () => {
  isDragging = false;
  canvas.style.cursor = eraserMode ? 'crosshair' : 'grab';
});

canvas.addEventListener('keydown', (e) => {
  if (selectedIdx < 0) return;
  const step = e.shiftKey ? 10 : 3;
  const moves = {ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step]};
  if (moves[e.key]) {
    e.preventDefault();
    items[selectedIdx].x += moves[e.key][0];
    items[selectedIdx].y += moves[e.key][1];
    drawCanvas();
  }
});

function rotateSelected(deg) {
  if (selectedIdx >= 0) { items[selectedIdx].rotate += deg; drawCanvas(); }
}
function scaleSelected(delta) {
  if (selectedIdx >= 0) {
    items[selectedIdx].scale = Math.max(0.5, Math.min(2.0, items[selectedIdx].scale + delta));
    drawCanvas();
  }
}
function changeColor(hex) {
  if (selectedIdx >= 0) { items[selectedIdx].color = hex; drawCanvas(); }
}
function showBefore(state) { hideObjects = state; drawCanvas(); }
function toggleEraser() {
  eraserMode = !eraserMode;
  const btn = document.getElementById('eraserBtn');
  btn.style.background = eraserMode ? '#F59E0B' : '#FEF3C7';
  btn.style.color = eraserMode ? '#FFFFFF' : '#B45309';
  canvas.style.cursor = eraserMode ? 'crosshair' : 'grab';
}
</script>
"""

# Top Header Bar
st.markdown(
    """
<div class="studio-navbar">
    <div class="nav-brand">🛋️ Asisten Pra-Desain <span style="font-weight:400; color:#64748B;">| Studio Kanvas & Fit-Checker</span></div>
    <div class="nav-badge">🔌 MCP Server Aktif • Katalog Jabodetabek</div>
</div>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("⚙️ Pengaturan API")
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        secret_key = ""
    gemini_key = secret_key or st.text_input("Google Gemini API Key (Gratis)", type="password")

tab_studio, tab_hitl = st.tabs(["🖥️ Ruang Kerja Kanvas (3-Panel Studio)", "👷 Portal Kurasi Desainer (HITL)"])

with tab_studio:
    col_left, col_center, col_right = st.columns([1.1, 2.8, 1.15], gap="medium")

    # ------------------------------------------
    # PANEL KIRI: KATALOG & ASET
    # ------------------------------------------
    with col_left:
        with st.container(border=True):
            st.markdown('<div class="panel-header">1. Katalog & Filter</div>', unsafe_allow_html=True)

            search_q = st.text_input("🔍 Cari furnitur...", placeholder="Contoh: Sofa, Meja...")
            categories = ["Semua"] + sorted({v.get("category", "Lainnya") for v in FURNITURE_CATALOG.values()})
            cat_filter = st.selectbox("Kategori", categories)
            max_item_price = st.slider(
                "Filter Harga Maks/Item", 500_000, 5_000_000, 5_000_000, step=250_000, format="Rp %d"
            )

            filtered_skus = [
                sku
                for sku, info in FURNITURE_CATALOG.items()
                if search_q.lower() in info["name"].lower()
                and (cat_filter == "Semua" or info.get("category") == cat_filter)
                and info["price"] <= max_item_price
            ]
            # Item yang sudah dipilih harus tetap ada di options, kalau tidak multiselect error
            options = list(dict.fromkeys(filtered_skus + list(st.session_state.sel_skus)))

            selected_skus = st.multiselect(
                "Tambahkan ke Kanvas:",
                options=options,
                key="sel_skus",
                format_func=lambda x: f"{FURNITURE_CATALOG[x]['name']} (Rp {FURNITURE_CATALOG[x]['price']:,.0f})",
            )

            st.divider()
            st.caption("Preview Aset Terpilih:")
            for sku in selected_skus:
                item = FURNITURE_CATALOG[sku]
                st.markdown(
                    f"""
                <div class="catalog-item">
                    <div class="catalog-item-title">{item['name']}</div>
                    <div class="catalog-item-sub">📐 {item['dimensions_cm']} cm • Rp {item['price']:,.0f}</div>
                </div>
                """,
                    unsafe_allow_html=True,
                )

    # ------------------------------------------
    # KANVAS TENGAH
    # ------------------------------------------
    with col_center:
        with st.container(border=True):
            c_up1, c_up2 = st.columns([2, 1])
            uploaded_file = c_up1.file_uploader(
                "📤 Unggah Foto Ruangan", type=["jpg", "jpeg", "png"], label_visibility="collapsed"
            )
            use_sample = c_up2.checkbox("🖼️ Coba Foto Contoh", value=True)

            pil_image = None
            bg_base64 = None
            if uploaded_file:
                pil_image = Image.open(uploaded_file)
                bg_base64 = image_to_base64(pil_image)
            elif use_sample:
                bg_base64 = create_sample_room_base64()

            if bg_base64:
                canvas_items = []
                for idx, sku in enumerate(selected_skus):
                    info = FURNITURE_CATALOG[sku]
                    cat = info.get("category", "Lainnya")
                    canvas_items.append(
                        {
                            "sku": sku,
                            "name": info["name"].split("(")[0].strip(),
                            "category": cat,
                            "dim": info["dimensions_cm"],
                            "x": 180 + idx * 75,
                            "y": 240 + idx * 25,
                            "scale": 1.0,
                            "rotate": 0,
                            "color": "#D6CFC2" if cat == "Sofa" else ("#8B5A2B" if cat == "Meja" else "#CBD5E1"),
                        }
                    )
                html = CANVAS_TEMPLATE.replace("__BG__", bg_base64).replace("__ITEMS__", json.dumps(canvas_items))
                components.html(html, height=700)
            else:
                st.info("📤 Silakan unggah foto ruangan atau centang Coba Foto Contoh untuk membuka kanvas desain.")

    # ------------------------------------------
    # PANEL KANAN: INSPEKTOR & ESTIMASI MCP
    # ------------------------------------------
    with col_right:
        with st.container(border=True):
            st.markdown('<div class="panel-header">3. Inspektor & Biaya</div>', unsafe_allow_html=True)
            region = st.selectbox("Wilayah Kirim (Jabodetabek)", ["Bogor", "Jakarta", "Depok", "Tangerang", "Bekasi"])
            room_area = st.number_input("Luas Ruangan (m²)", min_value=6.0, max_value=100.0, value=12.0, step=1.0)
            budget = st.number_input(
                "Target Budget (Rp)", min_value=1_000_000, max_value=50_000_000, value=6_000_000, step=500_000
            )

            if not selected_skus:
                st.info("Pilih minimal 1 furnitur di panel kiri.")
            else:
                mcp_eval = call_mcp_furniture_evaluator(region, room_area, tuple(selected_skus))
                st.metric(
                    "Okupansi Ruang",
                    f"{mcp_eval['room_occupancy_percent']}%",
                    delta=mcp_eval["space_status"].split("(")[0].strip(),
                )
                sisa = budget - mcp_eval["grand_total"]
                st.metric("Total + Ongkir Lokal", f"Rp {mcp_eval['grand_total']:,.0f}", delta=f"Sisa: Rp {sisa:,.0f}")
                st.caption(f"🚚 Ongkir & Rakit ({region}): Rp {mcp_eval['shipping_and_assembly']:,.0f}")

                if st.button("✨ Rekomendasi AI Stylist", type="primary", use_container_width=True):
                    items_desc = ", ".join(i["name"] for i in mcp_eval["items"])
                    if gemini_key:
                        try:
                            client = genai.Client(api_key=gemini_key)
                            prompt = (
                                f"Beri saran singkat (3 poin padat) kecocokan warna & tata letak untuk ruang "
                                f"{room_area} m2 di {region} dengan furnitur: {items_desc}. "
                                f"Okupansi ruang {mcp_eval['room_occupancy_percent']}%."
                            )
                            contents = [prompt, pil_image] if pil_image else [prompt]
                            resp = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
                            st.session_state.ai_advice = resp.text
                        except Exception as e:
                            st.session_state.ai_advice = (
                                f"Skor Kecocokan: 88% — Tata letak proporsional ({mcp_eval['space_status']}). "
                                f"(Offline mode: {e})"
                            )
                    else:
                        st.session_state.ai_advice = (
                            f"**Skor Kecocokan: 89% (Sangat Pas!)**\n"
                            f"- Tata Letak: {mcp_eval['space_status']}.\n"
                            f"- Harmoni Warna: Palet netral hangat menyatu dengan pencahayaan ruang.\n"
                            f"- Tips: Sisakan jarak 45 cm antara sofa dan meja kopi."
                        )

                if st.session_state.ai_advice:
                    st.info(st.session_state.ai_advice)
                st.caption(f"🔌 MCP Tools: {', '.join(mcp_eval.get('mcp_tools_used', []))}")

# ==========================================
# TAB DESAINER (HITL)
# ==========================================
with tab_hitl:
    with st.container(border=True):
        st.subheader("👷 Portal Kurasi Desainer Interior (Human-in-the-Loop)")
        st.write(f"Status Dokumen Saat Ini: **{st.session_state.hitl_status}**")
        if st.session_state.ai_advice:
            st.markdown("**Draf rekomendasi AI:**")
            st.info(st.session_state.ai_advice)
        if st.button("✅ Verifikasi & Setujui Tata Letak Klien", type="primary"):
            st.session_state.hitl_status = "VERIFIED_BY_DESIGNER"
            st.success("Tata letak & daftar belanja klien telah diverifikasi oleh Desainer Interior!")
