import json
from tools import email_tool, rss_tool, market_tool


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_emails",
            "description": (
                "Kullanıcının gelen kutusunda (e-posta) gönderen veya konu adına göre arama yapar "
                "ve son eşleşen mailleri özetlemek için döner. "
                "Örneğin 'okuldan mail var mı', 'son okunmamış mailler' gibi sorularda kullan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Gönderen veya konuda aranacak anahtar kelime (ör. 'gedik', 'okul', 'banka'). Tüm son mailler için boş bırak.",
                    },
                    "only_unread": {
                        "type": "boolean",
                        "description": "Sadece okunmamış mailleri getirmek için true.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "En fazla kaç mail getirileceği (varsayılan 5).",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_latest_news",
            "description": (
                "Finans, teknoloji veya dünya kategorilerindeki genel RSS haber kaynaklarından "
                "en son haberleri tarih sırasına göre çeker ve özetler. "
                "Örneğin 'bugün piyasalarda ne var', 'teknoloji haberlerini özetle', 'son dakika haberler' gibi genel sorularda kullan. "
                "Spesifik bir konu, ülke veya şirket soruluyorsa search_news aracını kullan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": ["finans", "teknoloji", "dunya", "tumu"],
                        "description": "Haber kategorisi (finans, teknoloji, dunya veya tumu).",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Getirilecek maksimum haber sayısı (varsayılan 8).",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_news",
            "description": (
                "Belirli bir konu, ülke, şirket veya kişi hakkında güncel Türkçe haber arar "
                "(ör. 'İran', 'Nvidia', 'BIST', 'Fed faiz kararı'). "
                "Kullanıcı spesifik bir konudaki son haberleri sorduğunda MUTLAKA bunu kullan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Aranacak konu veya anahtar kelime (ör. 'İran', 'SPK', 'yapay zeka').",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Getirilecek maksimum haber sayısı (varsayılan 8).",
                    },
                },
                "required": ["query"],
            },
        },
    },
        {
        "type": "function",
        "function": {
            "name": "get_market_data",
            "description": (
                "Döviz, kripto, BIST 100, endeksler ve ABD/BIST hisseleri için güncel fiyat, "
                "günlük yüzde değişim ve 52 haftalık dip/tepe bilgisini getirir. "
                "Örneğin 'dolar ne kadar', 'BIST 100 nasıl', 'NVDA fiyatı ne', 'AAPL son durum' gibi sorularda kullan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Hisse/varlık sembolü veya adı (ör. 'USDTRY=X', 'dolar', 'bist100', 'NVDA', 'AAPL', 'THYAO.IS').",
                    },
                },
                "required": ["symbol"],
            },
        },
    },

]


def execute_tool(name: str, arguments_json: str) -> str:
    try:
        args = json.loads(arguments_json) if arguments_json else {}
    except json.JSONDecodeError:
        args = {}

    if name == "search_emails":
        result = email_tool.search_emails(
            query=args.get("query", ""),
            only_unread=bool(args.get("only_unread", False)),
            limit=int(args.get("limit", 5)),
        )
        return json.dumps(result, ensure_ascii=False)

    if name == "get_latest_news":
        result = rss_tool.get_latest_news(
            category=args.get("category", "tumu"),
            limit=int(args.get("limit", 8)),
        )
        return json.dumps(result, ensure_ascii=False)

    if name == "search_news":
        result = rss_tool.search_news(
            query=args.get("query", ""),
            limit=int(args.get("limit", 8)),
        )
        return json.dumps(result, ensure_ascii=False)
    if name == "get_market_data":
        result = market_tool.get_market_data(symbol=args.get("symbol", ""))
        return json.dumps(result, ensure_ascii=False)

    return json.dumps({"ok": False, "error": f"Bilinmeyen araç: {name}"}, ensure_ascii=False)
