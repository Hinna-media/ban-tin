import os
import re
import json
import time
import datetime
import requests
import feedparser

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# Mở rộng nguồn tin để AI có đủ dữ liệu đối chiếu từ 2-4 nguồn cho mỗi sự kiện
RSS_FEEDS = [
    ("VnExpress - Tin nổi bật", "https://vnexpress.net/rss/tin-noi-bat.rss"),
    ("VnExpress - Số hóa & AI", "https://vnexpress.net/rss/so-hoa.rss"),
    ("VnExpress - Kinh doanh", "https://vnexpress.net/rss/kinh-doanh.rss"),
    ("Tuổi Trẻ - Tin mới", "https://tuoitre.vn/rss/tin-moi-nhat.rss"),
    ("CafeF - Thị trường & Doanh nghiệp", "https://cafef.vn/thi-truong.rss"),
    ("Google News - Truyền thông & Thương hiệu", "https://news.google.com/rss/search?q=truy%E1%BB%81n+th%C3%B4ng+OR+th%C6%B0%C6%A1ng+hi%E1%BB%87u+OR+marketing+OR+kh%E1%BB%A7ng+ho%E1%BA%A3ng&hl=vi&gl=VN&ceid=VN:vi"),
    ("Google News - Văn hóa & Giải trí", "https://news.google.com/rss/search?q=gi%E1%BA%A3i+tr%C3%AD+OR+xu+h%C6%B0%E1%BB%9Bng+OR+th%E1%BB%9Di+trang+OR+ngh%E1%BB%87+s%C4%A9&hl=vi&gl=VN&ceid=VN:vi"),
    ("The Verge - Tech & Culture", "https://www.theverge.com/rss/index.xml")
]

# Ảnh dự phòng thẩm mỹ cao theo chuyên mục nếu bài báo gốc chặn lấy ảnh
FALLBACK_IMAGES = {
    "Truyền thông": "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=1200&q=80",
    "Thương hiệu": "https://images.unsplash.com/photo-1542744173-8e7e53415bb0?auto=format&fit=crop&w=1200&q=80",
    "Công nghệ & AI": "https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=1200&q=80",
    "Thời sự": "https://images.unsplash.com/photo-1504711434969-e33886168f5c?auto=format&fit=crop&w=1200&q=80",
    "Phá bong bóng": "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=1200&q=80"
}

def extract_image_from_entry(entry):
    # 1. Tìm trong RSS summary
    summary = entry.get("summary", "")
    img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', summary)
    if img_match and img_match.group(1).startswith("http"):
        return img_match.group(1)
    # 2. Tìm trong media_content hoặc enclosures
    if "media_content" in entry and len(entry.media_content) > 0:
        url = entry.media_content[0].get("url", "")
        if url.startswith("http"):
            return url
    return ""

def fetch_og_image(article_url):
    if not article_url or "news.google.com" in article_url:
        return ""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        res = requests.get(article_url, headers=headers, timeout=5)
        if res.status_code == 200:
            match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', res.text, re.IGNORECASE)
            if not match:
                match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', res.text, re.IGNORECASE)
            if match and match.group(1).startswith("http"):
                return match.group(1)
    except Exception:
        pass
    return ""

def fetch_rss_items():
    articles = []
    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:6]:
                raw_summary = re.sub(r'<[^>]+>', '', entry.get("summary", ""))[:180]
                articles.append({
                    "source": source_name,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "image": extract_image_from_entry(entry),
                    "summary": raw_summary.strip()
                })
        except Exception as e:
            print(f"Lỗi đọc nguồn {source_name}: {e}")
    return articles

def generate_briefing(articles):
    prompt = f"""
Bạn là Giám đốc Biên tập sắc sảo chuẩn bị bản tin sáng cá nhân hóa cho Hinna (biệt danh: Meo Meo) — sinh viên năm 2 ngành Truyền thông đa phương tiện tại Việt Nam.

Dưới đây là danh sách các tin thô từ nhiều nguồn báo trong 24h qua:
{json.dumps(articles, ensure_ascii=False)}

NHIỆM VỤ QUAN TRỌNG:
1. Chọn ra đúng 5 sự việc/chủ đề đáng chú ý nhất (ưu tiên Truyền thông, Thương hiệu, Công nghệ/AI, Văn hóa/Giải trí). BẮT BUỘC có 1 tin thuộc nhóm "Phá bong bóng" (vấn đề vĩ mô, kinh tế, chính sách hoặc góc nhìn lạ nằm ngoài vùng thuật toán thông thường).
2. TỔNG HỢP ĐA NGUỒN: Với mỗi sự việc, hãy cố gắng gộp và đối chiếu thông tin từ 2 đến 4 bài báo/nguồn khác nhau trong danh sách đầu vào (nếu một sự kiện chỉ có 1 bài trực tiếp, hãy kết hợp thêm các bài liên quan cùng chủ đề/bối cảnh để góc nhìn đa chiều nhất) và liệt kê đầy đủ các nguồn đã dùng vào mảng "sources".
3. Viết một lời chào buổi sáng ngắn gọn, truyền cảm hứng dành riêng cho "Dear Hinna" hoặc "Dear Meo Meo" kèm 1 câu quote sắc sảo về tư duy truyền thông, sáng tạo hoặc phản biện.

Trả về JSON THUẦN TÚY theo đúng cấu trúc sau:
{{
  "greeting_title": "Dear Hinna (Meo Meo),",
  "daily_quote": "Câu quote truyền cảm hứng + lời nhắn ngắn gọn cho ngày mới (2-3 câu).",
  "articles": [
    {{
      "id": "tin-1",
      "category": "Truyền thông | Công nghệ & AI | Thời sự | Thương hiệu | Phá bong bóng",
      "title": "Tiêu đề báo chí sắc sảo, thu hút bằng tiếng Việt",
      "image_url": "Chọn 1 link ảnh tốt nhất từ trường 'image' của các bài liên quan (để trống nếu không có)",
      "summary_5w1h": {{
        "who": "Ai / Tổ chức nào liên quan?",
        "what": "Tổng hợp diễn biến cốt lõi từ các nguồn?",
        "when": "Thời điểm diễn ra?",
        "where": "Phạm vi / Địa điểm?",
        "why": "Nguyên nhân sâu xa / Động cơ đằng sau?",
        "how": "Cách thức triển khai / Diễn biến chi tiết?"
      }},
      "pr_lens": "Góc nhìn Chiến lược & PR: Bài học truyền thông, rủi ro khủng hoảng hoặc tác động tới thương hiệu/ngành (3-4 câu sâu sắc).",
      "critical_thinking": "Phản biện & Nghi vấn: Chỉ ra điểm mâu thuẫn giữa các nguồn (nếu có), góc khuất chưa được nhắc tới, hoặc 2 câu hỏi phản biện sắc bén.",
      "sources": [
        {{"name": "Tên nguồn 1", "url": "Link gốc 1"}},
        {{"name": "Tên nguồn 2", "url": "Link gốc 2"}}
      ]
    }}
  ]
}}
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }

    models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    last_error = ""

    for attempt in range(1, 5):
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            print(f"[Vòng {attempt}/4] Đang gọi {model}...")
            try:
                response = requests.post(url, json=payload, timeout=90)
                if response.status_code == 200:
                    data = response.json()
                    text_result = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text_result.startswith("```"):
                        text_result = text_result.strip("`").replace("json\n", "", 1).strip()
                    return json.loads(text_result)
                else:
                    last_error = f"{model} -> {response.status_code}: {response.text}"
                    print(f"Chưa thành công ({response.status_code}), chuyển hướng...")
            except Exception as e:
                last_error = f"{model} -> Exception: {e}"
                print(last_error)
            time.sleep(3)

        wait_seconds = attempt * 15
        print(f"Server Google đang bận, tự động đợi {wait_seconds} giây...")
        time.sleep(wait_seconds)

    raise Exception(f"Đã thử 4 vòng nhưng thất bại. Chi tiết: {last_error}")

def main():
    if not GEMINI_API_KEY:
        raise ValueError("Chưa cấu hình GEMINI_API_KEY!")

    articles = fetch_rss_items()
    result = generate_briefing(articles)

    # Bổ sung ảnh chất lượng cao cho từng bài nếu RSS chưa có ảnh
    for item in result.get("articles", []):
        img = item.get("image_url", "")
        if not img or not img.startswith("http"):
            for src in item.get("sources", []):
                og_img = fetch_og_image(src.get("url", ""))
                if og_img:
                    img = og_img
                    break
        if not img or not img.startswith("http"):
            cat = item.get("category", "Truyền thông")
            img = FALLBACK_IMAGES.get(cat, FALLBACK_IMAGES["Truyền thông"])
        item["image_url"] = img

    vn_time = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    output = {
        "updated_at": vn_time.strftime("%H:%M - %d/%m/%Y"),
        "greeting_title": result.get("greeting_title", "Dear Hinna (Meo Meo),"),
        "daily_quote": result.get("daily_quote", "Góc nhìn đa chiều tạo nên lợi thế."),
        "news": result.get("articles", [])
    }
