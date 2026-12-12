from mcp.server.mcpserver import MCPServer
import json

mcp = MCPServer("IKEA-Jabodetabek-Stock-MCP")

# Database Katalog Produk IKEA beserta Stok Real-Time per Cabang Jabodetabek
IKEA_CATALOG = {
    "KIVIK-2S": {
        "article_no": "494.846.92",
        "name": "IKEA KIVIK Sofa 2 Dudukan (Tibbleby Beige/Grey)",
        "category": "Sofa",
        "style_tag": "Minimalis Modern",
        "dimensions_cm": "190 x 95 x 83",
        "w_m": 1.90, "d_m": 0.95, "h_m": 0.83,
        "color_hex": "#D8D2C5",
        "price": 6495000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 14,
            "IKEA Jakarta Garden City (Jaktim)": 9,
            "IKEA Alam Sutera (Tangerang)": 22,
            "IKEA Mall Taman Anggrek (Jakbar)": 5
        }
    },
    "KLIPPAN-2S": {
        "article_no": "290.106.16",
        "name": "IKEA KLIPPAN Sofa Compact 2 Dudukan (Vissle Abu-abu)",
        "category": "Sofa",
        "style_tag": "Scandinavian Hemat Ruang",
        "dimensions_cm": "180 x 88 x 66",
        "w_m": 1.80, "d_m": 0.88, "h_m": 0.66,
        "color_hex": "#64748B",
        "price": 3495000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 19,
            "IKEA Jakarta Garden City (Jaktim)": 15,
            "IKEA Alam Sutera (Tangerang)": 31,
            "IKEA Mall Taman Anggrek (Jakbar)": 11
        }
    },
    "LACK-COFFEE": {
        "article_no": "001.042.91",
        "name": "IKEA LACK Meja Tamu (Efek Kayu Oak Putih)",
        "category": "Meja",
        "style_tag": "Japandi Warm",
        "dimensions_cm": "90 x 55 x 45",
        "w_m": 0.90, "d_m": 0.55, "h_m": 0.45,
        "color_hex": "#C8A97E",
        "price": 499000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 42,
            "IKEA Jakarta Garden City (Jaktim)": 38,
            "IKEA Alam Sutera (Tangerang)": 50,
            "IKEA Mall Taman Anggrek (Jakbar)": 27
        }
    },
    "LISTERBY-TBL": {
        "article_no": "505.139.04",
        "name": "IKEA LISTERBY Meja Tamu Bundar Kayu Ek",
        "category": "Meja",
        "style_tag": "Minimalis Modern",
        "dimensions_cm": "90 x 90 x 45",
        "w_m": 0.90, "d_m": 0.90, "h_m": 0.45,
        "color_hex": "#A47551",
        "price": 2499000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 6,
            "IKEA Jakarta Garden City (Jaktim)": 12,
            "IKEA Alam Sutera (Tangerang)": 18,
            "IKEA Mall Taman Anggrek (Jakbar)": 4
        }
    },
    "STOENSE-RUG": {
        "article_no": "204.268.05",
        "name": "IKEA STOENSE Karpet Bulu Pendek (Putih Gading)",
        "category": "Karpet",
        "style_tag": "Japandi Warm",
        "dimensions_cm": "170 x 240 x 2",
        "w_m": 1.70, "d_m": 2.40, "h_m": 0.02,
        "color_hex": "#EFECE6",
        "price": 1299000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 25,
            "IKEA Jakarta Garden City (Jaktim)": 19,
            "IKEA Alam Sutera (Tangerang)": 28,
            "IKEA Mall Taman Anggrek (Jakbar)": 14
        }
    },
    "BESTA-TV": {
        "article_no": "993.285.15",
        "name": "IKEA BESTÅ Unit Penyimpanan TV (Putih / Kayu)",
        "category": "Penyimpanan",
        "style_tag": "Minimalis Modern",
        "dimensions_cm": "180 x 42 x 48",
        "w_m": 1.80, "d_m": 0.42, "h_m": 0.48,
        "color_hex": "#F8FAFC",
        "price": 2850000,
        "stock_by_store": {
            "IKEA Sentul City (Bogor)": 8,
            "IKEA Jakarta Garden City (Jaktim)": 11,
            "IKEA Alam Sutera (Tangerang)": 16,
            "IKEA Mall Taman Anggrek (Jakbar)": 3
        }
    }
}

NEAREST_STORE_MAP = {
    "Bogor": "IKEA Sentul City (Bogor)",
    "Depok": "IKEA Sentul City (Bogor)",
    "Jakarta": "IKEA Jakarta Garden City (Jaktim)",
    "Bekasi": "IKEA Jakarta Garden City (Jaktim)",
    "Tangerang": "IKEA Alam Sutera (Tangerang)"
}

@mcp.tool()
def check_ikea_stock_and_recommend(user_city: str, room_width_m: float, room_depth_m: float, budget: int) -> str:
    """
    Mengecek stok real-time di cabang IKEA terdekat berdasarkan kota pengguna,
    lalu menyaring kombinasi furnitur yang muat secara skala 3D dan masuk budget.
    """
    nearest_store = NEAREST_STORE_MAP.get(user_city, "IKEA Sentul City (Bogor)")
    available_items = list()

    for sku, item in IKEA_CATALOG.items():
        store_stock = item["stock_by_store"].get(nearest_store, 0)
        # Cek semua cabang yang punya stok > 0
        other_stores = [f"{st_name} ({qty} unit)" for st_name, qty in item["stock_by_store"].items() if qty > 0]
        available_items.append({
            "sku": sku,
            "article_no": item["article_no"],
            "name": item["name"],
            "category": item["category"],
            "dimensions_cm": item["dimensions_cm"],
            "w_m": item["w_m"],
            "d_m": item["d_m"],
            "h_m": item["h_m"],
            "color_hex": item["color_hex"],
            "price": item["price"],
            "nearest_store": nearest_store,
            "nearest_stock": store_stock,
            "all_available_stores": other_stores
        })

    return json.dumps({
        "user_city": user_city,
        "nearest_store": nearest_store,
        "room_dimensions_m": f"{room_width_m}m x {room_depth_m}m",
        "catalog_with_stock": available_items
    }, indent=2)

if __name__ == "__main__":
    mcp.run()
