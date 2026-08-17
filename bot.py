import os, re, html, sqlite3
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
DB = "seen.db"

FEEDS = [
    ("ForexLive Central Bank", "https://www.forexlive.com/feed/centralbank"),
    ("ForexLive News", "https://www.forexlive.com/feed/news"),
    ("ForexFactory", "https://www.forexfactory.com/news.xml"),
]

PAIRS = {
    "XAUUSD": ["gold","xau","fed","fomc","powell","usd","yields","inflation","cpi","ppi","nfp"],
    "EURUSD": ["eur","euro","ecb","lagarde","usd","fed","fomc"],
    "GBPUSD": ["gbp","pound","sterling","boe","bailey","usd","fed","fomc"],
    "USDJPY": ["usd","fed","fomc","jpy","yen","boj","ueda"],
    "AUDUSD": ["aud","aussie","rba","usd","fed","china"],
    "NZDUSD": ["nzd","kiwi","rbnz","usd","fed"],
    "USDCAD": ["usd","fed","cad","boc","oil","crude"],
    "USDCHF": ["usd","fed","chf","snb","swiss"],
    "EURGBP": ["eur","ecb","gbp","boe"],
    "EURJPY": ["eur","ecb","jpy","boj"],
    "GBPJPY": ["gbp","boe","jpy","boj"],
}

HIGH = ["fed","fomc","powell","ecb","lagarde","boe","bailey","boj","ueda",
        "rba","rbnz","boc","snb","rate cut","rate hike","interest rate",
        "cpi","inflation","nfp","nonfarm","payroll","unemployment",
        "pce","ppi","yields","qe","qt","quantitative easing",
        "quantitative tightening","tariff","sanctions","war","geopolitical",
        "risk-off","risk on"]

def init():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS seen(link TEXT PRIMARY KEY)")
    con.commit(); con.close()

def already(link):
    con=sqlite3.connect(DB)
    x=con.execute("SELECT 1 FROM seen WHERE link=?", (link,)).fetchone()
    con.close()
    return x is not None

def remember(link):
    con=sqlite3.connect(DB)
    con.execute("INSERT OR IGNORE INTO seen VALUES(?)",(link,))
    con.commit(); con.close()

def clean(x):
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>"," ",x or ""))).strip()

def get_feed(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=20) as r:
        return ET.fromstring(r.read())

def tag_text(e, name):
    x=e.find(name)
    return x.text if x is not None and x.text else ""

def send(text):
    data=urllib.parse.urlencode({"chat_id":CHAT_ID,"text":text,"parse_mode":"HTML"}).encode()
    req=urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage",data=data)
    urllib.request.urlopen(req,timeout=20).read()

def main():
    init()
    for source,url in FEEDS:
        try:
            root=get_feed(url)
        except Exception:
            continue
        for item in list(root.iter()):
            if item.tag.lower().endswith(("item","entry")):
                title=clean(tag_text(item,"title"))
                link=tag_text(item,"link").strip()
                if not link:
                    for c in item:
                        if c.tag.lower().endswith("link") and c.attrib.get("href"):
                            link=c.attrib["href"]; break
                text=(title+" "+clean(tag_text(item,"description"))).lower()
                if not link or already(link):
                    continue
                impact=sum(1 for k in HIGH if k in text)
                pairs=[p for p,keys in PAIRS.items() if any(k in text for k in keys)]
                if impact < 2 or not pairs:
                    remember(link); continue
                if any(k in text for k in ["rate cut","dovish","weak dollar","yields fall","cpi drops","risk-off"]):
                    bias="🟢 بایەخی ئەرێنی"
                elif any(k in text for k in ["rate hike","hawkish","strong dollar","yields rise","cpi beats"]):
                    bias="🔴 بایەخی نەرێنی"
                else:
                    bias="⚪ بێلایەن"
                msg=(f"<b>🚨 Macro FX News</b>\n\n"
                     f"📰 <b>{html.escape(title)}</b>\n"
                     f"🔥 کاریگەری: <b>HIGH</b>\n"
                     f"📊 بایەخ: <b>{bias}</b>\n"
                     f"💱 دراو/دارایی: <b>{', '.join(pairs)}</b>\n"
                     f"🏢 سەرچاوە: <b>{html.escape(source)}</b>\n\n"
                     f'🔗 <a href="{html.escape(link,quote=True)}">خوێندنەوەی هەواڵ</a>')
                try: send(msg)
                except Exception: pass
                remember(link)

if __name__=="__main__":
    main()
