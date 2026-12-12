from mcp.server.mcpserver import MCPServer
import json

mcp = MCPServer("RAB-Kilat-Jabodetabek")

JABODETABEK_PRICES = {
    "PEK-CAT-DINDING": {
        "name": "Pengecatan Dinding Interior (2 Lapis)",
        "unit": "m2",
        "prices": {
            "Jakarta": {"Ekonomis": 38000, "Standard": 52000, "Premium": 75000},
            "Bogor": {"Ekonomis": 32000, "Standard": 45000, "Premium": 65000},
            "Depok": {"Ekonomis": 34000, "Standard": 47000, "Premium": 68000},
            "Tangerang": {"Ekonomis": 35000, "Standard": 48000, "Premium": 70000},
            "Bekasi": {"Ekonomis": 34000, "Standard": 47000, "Premium": 68000},
        }
    },
    "PEK-LNT-VINYL": {
        "name": "Pemasangan Lantai Vinyl / SPC + Underlayer",
        "unit": "m2",
        "prices": {
            "Jakarta": {"Ekonomis": 185000, "Standard": 245000, "Premium": 340000},
            "Bogor": {"Ekonomis": 165000, "Standard": 220000, "Premium": 310000},
            "Depok": {"Ekonomis": 170000, "Standard": 225000, "Premium": 315000},
            "Tangerang": {"Ekonomis": 175000, "Standard": 230000, "Premium": 320000},
            "Bekasi": {"Ekonomis": 170000, "Standard": 225000, "Premium": 315000},
        }
    },
    "PEK-PLF-GYPSUM": {
        "name": "Plafon Gypsum Rangka Hollow + Cat",
        "unit": "m2",
        "prices": {
            "Jakarta": {"Ekonomis": 145000, "Standard": 180000, "Premium": 230000},
            "Bogor": {"Ekonomis": 125000, "Standard": 155000, "Premium": 200000},
            "Depok": {"Ekonomis": 130000, "Standard": 160000, "Premium": 210000},
            "Tangerang": {"Ekonomis": 135000, "Standard": 165000, "Premium": 215000},
            "Bekasi": {"Ekonomis": 130000, "Standard": 160000, "Premium": 210000},
        }
    },
    "PEK-LST-LAMPU": {
        "name": "Instalasi Titik Lampu & Downlight LED",
        "unit": "titik",
        "prices": {
            "Jakarta": {"Ekonomis": 180000, "Standard": 250000, "Premium": 380000},
            "Bogor": {"Ekonomis": 150000, "Standard": 210000, "Premium": 320000},
            "Depok": {"Ekonomis": 160000, "Standard": 220000, "Premium": 340000},
            "Tangerang": {"Ekonomis": 165000, "Standard": 225000, "Premium": 350000},
            "Bekasi": {"Ekonomis": 160000, "Standard": 220000, "Premium": 340000},
        }
    },
    "PEK-PRT-KISI": {
        "name": "Aksen Kisi-Kisi WPC / Wood Panel Dinding",
        "unit": "m2",
        "prices": {
            "Jakarta": {"Ekonomis": 320000, "Standard": 450000, "Premium": 620000},
            "Bogor": {"Ekonomis": 280000, "Standard": 390000, "Premium": 550000},
            "Depok": {"Ekonomis": 290000, "Standard": 410000, "Premium": 570000},
            "Tangerang": {"Ekonomis": 300000, "Standard": 420000, "Premium": 580000},
            "Bekasi": {"Ekonomis": 290000, "Standard": 410000, "Premium": 570000},
        }
    }
}

@mcp.tool()
def search_work_catalog() -> str:
    """Mengambil daftar kode pekerjaan renovasi yang tersedia."""
    catalog = [
        {"work_code": code, "work_name": info["name"], "unit": info["unit"]}
        for code, info in JABODETABEK_PRICES.items()
    ]
    return json.dumps(catalog, indent=2)

@mcp.tool()
def calculate_total_rab(region: str, tier: str, items: list) -> str:
    """Menghitung RAB deterministik berdasarkan wilayah Jabodetabek dan tier material."""
    if region not in ("Jakarta", "Bogor", "Depok", "Tangerang", "Bekasi"):
        return json.dumps({"error": f"Wilayah {region} tidak didukung."})
    
    if tier not in ("Ekonomis", "Standard", "Premium"):
        tier = "Standard"

    breakdown = list()
    subtotal = 0

    for item in items:
        code = item.get("work_code")
        vol = float(item.get("volume", 0))
        if code in JABODETABEK_PRICES and vol > 0:
            work_info = JABODETABEK_PRICES[code]
            unit_price = work_info["prices"][region][tier]
            total_item = unit_price * vol
            subtotal += total_item
            breakdown.append({
                "work_code": code,
                "work_name": work_info["name"],
                "volume": vol,
                "unit": work_info["unit"],
                "unit_price": unit_price,
                "total_price": total_item
            })

    contingency = subtotal * 0.10
    grand_total = subtotal + contingency

    return json.dumps({
        "region": region,
        "tier": tier,
        "items": breakdown,
        "subtotal": subtotal,
        "contingency_10_percent": contingency,
        "grand_total": grand_total
    }, indent=2)

if __name__ == "__main__":
    mcp.run()
