from mcp.server.mcpserver import MCPServer
import json

mcp = MCPServer("Asisten-Pra-Desain-Furniture-MCP")

# Database Katalog Furnitur Lokal Jabodetabek (Dimensi dalam cm, Harga dalam Rupiah)
FURNITURE_CATALOG = {
    "FUR-SOFA-2S": {
        "name": "Sofa Minimalis 2-Seater (Linen Cream/Grey)",
        "category": "Sofa",
        "dimensions_cm": "150 x 80 x 82",
        "footprint_m2": 1.20,
        "color_tone": "Netral Hangat (Cream / Abu Muda)",
        "price": 2450000
    },
    "FUR-SOFA-L": {
        "name": "Sofa L-Shape Sudut Compact (Velvet Sage/Beige)",
        "category": "Sofa",
        "dimensions_cm": "210 x 145 x 85",
        "footprint_m2": 2.40,
        "color_tone": "Earth Tone (Sage Green / Beige)",
        "price": 4200000
    },
    "FUR-MEJA-KOPI": {
        "name": "Meja Kopi Kayu Oak & Rangka Besi",
        "category": "Meja",
        "dimensions_cm": "100 x 50 x 42",
        "footprint_m2": 0.50,
        "color_tone": "Natural Wood & Hitam Matte",
        "price": 850000
    },
    "FUR-KARPET-NORDIC": {
        "name": "Karpet Bulu Halus Motif Geometris Nordic",
        "category": "Karpet",
        "dimensions_cm": "160 x 230 x 1",
        "footprint_m2": 3.68,
        "color_tone": "Putih Gading & Garis Abu",
        "price": 620000
    },
    "FUR-LAMPU-ARC": {
        "name": "Standing Lamp Minimalis Warm White",
        "category": "Pencahayaan",
        "dimensions_cm": "35 x 35 x 165",
        "footprint_m2": 0.12,
        "color_tone": "Kuning Emas / Hitam",
        "price": 480000
    },
    "FUR-RAK-TV": {
        "name": "Credenza / Rak TV Japandi Kayu Sungkai",
        "category": "Penyimpanan",
        "dimensions_cm": "140 x 40 x 50",
        "footprint_m2": 0.56,
        "color_tone": "Kayu Terang Natural",
        "price": 1350000
    }
}

# Tarif Ongkir & Jasa Perakitan Lokal Jabodetabek
SHIPPING_RATES = {
    "Bogor": 150000,
    "Jakarta": 200000,
    "Depok": 175000,
    "Tangerang": 225000,
    "Bekasi": 200000
}

@mcp.tool()
def list_furniture_catalog() -> str:
    """Mengambil seluruh daftar katalog furnitur beserta dimensi dan harganya."""
    items = list()
    for code, info in FURNITURE_CATALOG.items():
        items.append({
            "sku": code,
            "name": info["name"],
            "category": info["category"],
            "dimensions_cm": info["dimensions_cm"],
            "color_tone": info["color_tone"],
            "price": info["price"]
        })
    return json.dumps(items, indent=2)

@mcp.tool()
def evaluate_furniture_bundle(region: str, room_area_m2: float, selected_skus: list) -> str:
    """
    Menghitung total biaya belanja furnitur + ongkir lokal Jabodetabek,
    serta mengevaluasi rasio keterisian ruang (space occupancy) secara deterministik.
    """
    if region not in SHIPPING_RATES:
        region = "Bogor"

    cart = list()
    subtotal = 0
    total_footprint = 0.0

    for sku in selected_skus:
        if sku in FURNITURE_CATALOG:
            item = FURNITURE_CATALOG[sku]
            subtotal += item["price"]
            # Karpet tidak mengurangi area jalan, hanya furnitur berdiri
            if item["category"] != "Karpet":
                total_footprint += item["footprint_m2"]
            cart.append({
                "sku": sku,
                "name": item["name"],
                "dimensions_cm": item["dimensions_cm"],
                "color_tone": item["color_tone"],
                "price": item["price"]
            })

    shipping_fee = SHIPPING_RATES[region] if len(cart) > 0 else 0
    grand_total = subtotal + shipping_fee
    occupancy_pct = round((total_footprint / max(room_area_m2, 1.0)) * 100, 1)

    # Penilaian ergonomi ruang otomatis
    if occupancy_pct <= 35:
        space_status = "Sangat Lega (Alur jalan sangat nyaman)"
    elif occupancy_pct <= 55:
        space_status = "Proporsional (Ideal untuk ruang keluarga/tamu)"
    else:
        space_status = "Terlalu Padat (Disarankan kurangi ukuran furnitur)"

    return json.dumps({
        "region": region,
        "items": cart,
        "subtotal_furniture": subtotal,
        "shipping_and_assembly": shipping_fee,
        "grand_total": grand_total,
        "total_footprint_m2": round(total_footprint, 2),
        "room_occupancy_percent": occupancy_pct,
        "space_status": space_status
    }, indent=2)

if __name__ == "__main__":
    mcp.run()
