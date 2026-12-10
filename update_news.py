import os
import re
import html
import json
import time
import datetime
import requests
import feedparser

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

RSS_FEEDS = [
    ("VnExpress - Tin nổi bật", "https://vnexpress.net/rss/tin-noi-bat.rss"),
    ("VnExpress - Số hóa & AI", "https://vnexpress.net/rss/so-hoa.rss"),
    ("VnExpress - Kinh doanh", "https://vnexpress.net/rss/kinh-doanh.rss"),
    ("VnExpress - Giải trí", "https://vnexpress.net/rss/giai-tri.rss"),
    ("Tuổi Trẻ - Tin mới", "https://tuoitre.vn/rss/tin-moi-nhat.rss"),
    ("Thanh Niên - Thời sự", "https://thanhnien.vn/rss/thoi-su.rss"),
    ("Dân Trí - Sự kiện", "https://dantri.com.vn/rss/su-kien.rss"),
    ("CafeF - Doanh nghiệp", "https://cafef.vn/doanh-nghiep.rss"),
    ("GenK - Công nghệ & Truyền thông số", "https://genk.vn/rss/home.rss"),
    ("Google News - Truyền thông & Thương hiệu", "https://news.google.com/rss/search?q=truy%E1%BB%81n+th%C3%B4ng+OR+th%C6%B0%C6%A1ng+hi%E1%BB%87u+OR+marketing+OR+kh%E1%BB%A7ng+ho%E1%BA%A3ng&hl=vi&gl=VN&ceid=VN:vi"),
    ("The Verge - Tech & Culture", "https://www.theverge.com/rss/index.xml")
]

FALLBACK_IMAGES = {
    "Truyền thông": "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=1200&q=80",
    "Thương hiệu": "https://images.unsplash.com/photo-1542744173-8e7e53415bb0?auto=format&fit=crop&w=1200&q=80",
    "Công nghệ & AI": "https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=1200&q=80",
    "Thời sự": "https://images.unsplash.com/photo-1504711434969-e33886168f5c?auto=format&fit=crop&w=1200&q=80",
    "Phá bong bóng": "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=1200&q=80"
}

def clean_html(raw_html):
    text = re.sub(r'<script[^>]*>.*?</script>', ' ', raw_html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<style[^>]*>.*?</style>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = html.unescape(text)
    return re.sub(r'\s+', ' ', text).strip()

def extract_image_from_entry(entry):
    summary = entry.get("summary", "")
    img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', summary)
    if img_match and img_match.group(1).startswith("http"):
        return img_match.group(1)
    if "media_content" in entry and len(entry.media_content) > 0:
        url = entry.media_content[0].get("url", "")
        if url.startswith("http"):
            return url
    return ""

def scrape_full_article(article_url):
    if not article_url or "news.google.com" in article_url:
        return "", ""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        res = requests.get(article_url, headers=headers, timeout=8)
        if res.status_code != 200:
            return "", ""
        res.encoding = res.apparent_encoding or "utf-8"
        page_html = res.text

        og_img = ""
        img_match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', page_html, re.IGNORECASE)
        if not img_match:
            img_match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', page_html, re.IGNORECASE)
        if img_match and img_match.group(1).startswith("http"):
            og_img = img_match.group(1)

        paragraphs = re.findall(r'<p[^>]*>(.*?)</p>', page_html, flags=re.DOTALL | re.IGNORECASE)
        clean_paras = []
        for p in paragraphs:
            p_text = clean_html(p)
            if len(p_text) > 60 and not any(skip in p_text.lower() for skip in ["cookie", "bản quyền", "đăng nhập", "quảng cáo", "theo dõi chúng tôi"]):
                clean_paras.append(p_text)

        full_text = "\n".join(clean_paras)[:2600]
        return og_img, full_text
    except Exception:
        return "", ""

def fetch_rss_items():
    articles = []
    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:4]:
                raw_summary = clean_html(entry.get("summary", ""))[:180]
                articles.append({
                    "source": source_name,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "image": extract_image_from_entry(entry),
                    "summary": raw_summary
                })
        except Exception as e:
            print(f"Lỗi đọc nguồn {source_name}: {e}")
    return articles

def call_gemini_json(prompt, max_attempts=6):
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    last_error = ""

    for attempt in range(1, max_attempts + 1):
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            print(f"[Vòng {attempt}/{max_attempts}] Đang gọi {model}...")
            try:
                response = requests.post(url, json=payload, timeout=110)
                if response.status_code == 200:
                    data = response.json()
                    text_result = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text_result.startswith("```"):
                        text_result = text_result.strip("`").replace("json\n", "", 1).strip()
                    return json.loads(text_result)
                else:
                    last_error = f"{model} -> {response.status_code}: {response.text}"
                    print(f"Chưa thành công ({response.status_code}), thử tiếp...")
            except Exception as e:
                last_error = f"{model} -> Exception: {e}"
                print(last_error)
            time.sleep(4)

        wait_seconds = min(attempt * 15, 60)
        print(f"Server Google đang bận, đợi {wait_seconds} giây...")
        time.sleep(wait_seconds)

    raise Exception(f"Gọi Gemini thất bại sau {max_attempts} vòng. Chi tiết: {last_error}")

def select_top_stories(articles):
    prompt = f"""
Bạn là Tổng biên tập đang chọn tin cho Hinna — sinh viên ngành Truyền thông đa phương tiện.
Danh sách các tin mới nhất trong 24h qua:
{json.dumps(articles, ensure_ascii=False)}

Chọn đúng 5 sự việc/chủ đề có giá trị thảo luận cao nhất (ưu tiên Truyền thông, Thương hiệu, Công nghệ/AI, Văn hóa/Giải trí). BẮT BUỘC có 1 chủ đề thuộc nhóm "Phá bong bóng" (kinh tế vĩ mô, chính sách hoặc xu hướng xã hội nằm ngoài vùng thuật toán thông thường).
Với mỗi chủ đề, gom 2 đến 3 bài báo liên quan nhất trong danh sách trên.

Trả về JSON THUẦN TÚY dạng mảng 5 object:
[
  {{
    "category": "Truyền thông | Công nghệ & AI | Thời sự | Thương hiệu | Phá bong bóng",
    "topic_hint": "Tên ngắn gọn của sự việc",
    "selected_articles": [
      {{"source": "Tên nguồn", "title": "Tiêu đề gốc", "link": "URL gốc", "image": "URL ảnh nếu có", "summary": "Tóm tắt RSS"}}
    ]
  }}
]
"""
    return call_gemini_json(prompt)

def write_deep_briefings(enriched_topics):
    prompt = f"""
Bạn là Giám đốc Chiến lược Truyền thông viết ấn bản chuyên sâu dành riêng cho Hinna (biệt danh thân mật: Meo Meo) — sinh viên năm 2 ngành Truyền thông đa phương tiện tại Việt Nam.

Dưới đây là 5 chủ đề đã được thu thập TOÀN VĂN nội dung từ nhiều nguồn báo khác nhau:
{json.dumps(enriched_topics, ensure_ascii=False)}

QUY TẮC VĂN PHONG & BỐ CỤC (BẮT BUỘC TUÂN THỦ):
1. KHÔNG CHÈN TIẾNG ANH THỪA: Tuyệt đối không viết từ tiếng Việt rồi mở ngoặc giải thích bằng tiếng Anh đồng nghĩa (cấm viết kiểu: "khủng hoảng truyền thông (media crisis)", "định vị thương hiệu (brand positioning)"). Chỉ dùng từ tiếng Anh nếu đó là thuật ngữ chuyên ngành quốc tế không có từ tiếng Việt thay thế gọn hơn (như PR, KPI, AI, Data Center).
2. TÁCH BIỆT TÊN GỌI: Ở "greeting_title" chỉ viết "Dear Meo Meo," (tuyệt đối không viết ghép cả Hinna và Meo Meo cạnh nhau). Trong "daily_quote" có thể xưng gọi "Meo Meo" hoặc "Hinna" một cách tự nhiên, chỉ dùng một tên.
3. CHIỀU SÂU NỘI DUNG:
   - "deep_dive": Viết 3 đoạn văn mạch lạc (ngăn cách bằng \\n\\n, tổng ~300-400 chữ) kể rõ bối cảnh, diễn biến, số liệu thực tế và nút thắt vấn đề.
   - "key_quotes": Trích 1 câu nói nguyên văn hoặc luận điểm đắt giá nhất, ngắn gọn súc tích (dưới 45 chữ) để trình bày đẹp ở cột hẹp bên trái.
   - "core_message": Phân tích rõ mục đích của bài viết và thông điệp cốt lõi mà truyền thông/chủ thể muốn truyền tải (3-4 câu sắc sảo).
   - "pr_lens": Bài học chiến lược PR, quản trị danh tiếng hoặc rủi ro khủng hoảng (3 câu).
   - "critical_thinking": Điểm mâu thuẫn giữa các nguồn, góc khuất bị bỏ qua hoặc 2 câu hỏi phản biện sắc bén (3 câu).

Trả về JSON THUẦN TÚY theo cấu trúc:
{{
  "greeting_title": "Dear Meo Meo,",
  "daily_quote": "Lời nhắn buổi sáng truyền cảm hứng + 1 câu quote sắc sảo về tư duy truyền thông và phản biện (2 câu).",
  "articles": [
    {{
      "id": "tin-1",
      "category": "Truyền thông | Công nghệ & AI | Thời sự | Thương hiệu | Phá bong bóng",
      "title": "Tiêu đề báo chí sắc sảo bằng tiếng Việt",
      "image_url": "Link ảnh đẹp nhất từ dữ liệu đầu vào",
      "deep_dive": "Đoạn 1...\\n\\nĐoạn 2...\\n\\nĐoạn 3...",
      "core_message": "Mục đích và thông điệp cốt lõi...",
      "key_quotes": [
        {{
          "quote": "Câu nói nguyên văn hoặc luận điểm đắt giá nhất...",
          "speaker": "Tên nhân vật / Chức danh hoặc Tên báo"
        }}
      ],
      "summary_5w1h": {{
        "who": "Chủ thể liên quan",
        "what": "Sự việc cốt lõi",
        "when": "Thời điểm",
        "where": "Địa điểm / Phạm vi",
        "why": "Nguyên nhân sâu xa",
        "how": "Cách thức diễn ra"
      }},
      "pr_lens": "Góc nhìn PR...",
      "critical_thinking": "Phản biện...",
      "sources": [
        {{"name": "Tên nguồn 1", "url": "Link gốc 1"}},
        {{"name": "Tên nguồn 2", "url": "Link gốc 2"}}
      ]
    }}
  ]
}}
"""
    return call_gemini_json(prompt)

def main():
    if not GEMINI_API_KEY:
        raise ValueError("Chưa cấu hình GEMINI_API_KEY!")

    raw_articles = fetch_rss_items()
    topics = select_top_stories(raw_articles)

    enriched_topics = []
    for topic in topics:
        full_articles_data = []
        best_image = ""
        for item in topic.get("selected_articles", [])[:3]:
            link = item.get("link", "")
            og_img, full_text = scrape_full_article(link)
            img = og_img or item.get("image", "")
            if not best_image and img.startswith("http"):
                best_image = img
            full_articles_data.append({
                "source": item.get("source", ""),
                "title": item.get("title", ""),
                "link": link,
                "content": full_text if full_text else item.get("summary", "")
            })

        cat = topic.get("category", "Truyền thông")
        if not best_image:
            best_image = FALLBACK_IMAGES.get(cat, FALLBACK_IMAGES["Truyền thông"])

        enriched_topics.append({
            "category": cat,
            "topic_hint": topic.get("topic_hint", ""),
            "best_image": best_image,
            "articles": full_articles_data
        })

    result = write_deep_briefings(enriched_topics)

    for idx, item in enumerate(result.get("articles", [])):
        if not item.get("image_url") or not str(item.get("image_url")).startswith("http"):
            fallback = enriched_topics[idx]["best_image"] if idx < len(enriched_topics) else FALLBACK_IMAGES["Truyền thông"]
            item["image_url"] = fallback

    vn_time = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    output = {
        "updated_at": vn_time.strftime("%H:%M - %d/%m/%Y"),
        "greeting_title": result.get("greeting_title", "Dear Meo Meo,"),
        "daily_quote": result.get("daily_quote", "Đọc sâu để thấy bản chất, đặt nghi vấn để giữ vững lập trường."),
        "news": result.get("articles", [])
    }

    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("Hoàn tất cập nhật ấn bản v4.1!")

if __name__ == "__main__":
    main()
