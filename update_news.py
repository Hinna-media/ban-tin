import os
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
    ("Google News - Truyền thông", "https://news.google.com/rss/search?q=truy%E1%BB%81n+th%C3%B4ng+OR+th%C6%B0%C6%A1ng+hi%E1%BB%87u+OR+marketing&hl=vi&gl=VN&ceid=VN:vi"),
    ("The Verge - Tech", "https://www.theverge.com/rss/index.xml")
]

def fetch_rss_items():
    articles = []
    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:5]:
                articles.append({
                    "source": source_name,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "summary": entry.get("summary", "")[:150]
                })
        except Exception as e:
            print(f"Lỗi đọc nguồn {source_name}: {e}")
    return articles

def generate_briefing(articles):
    prompt = f"""
Bạn là biên tập viên tin tức cho sinh viên ngành Truyền thông đa phương tiện tại Việt Nam.
Danh sách tin thô 24h qua:
{json.dumps(articles, ensure_ascii=False)}

Chọn đúng 5 sự việc đáng chú ý nhất (ưu tiên Truyền thông, Thương hiệu, Công nghệ/AI, Xã hội). BẮT BUỘC có 1 tin thuộc nhóm "Phá bong bóng" (vĩ mô, chính trị, kinh tế hoặc xu hướng lạ ngoài gu giải trí thông thường).

Trả về JSON THUẦN TÚY (mảng 5 object) theo cấu trúc:
[
  {{
    "id": "tin-1",
    "category": "Truyền thông | Công nghệ & AI | Thời sự | Thương hiệu | Phá bong bóng",
    "title": "Tiêu đề ngắn gọn, sắc sảo bằng tiếng Việt",
    "summary_5w1h": {{
      "who": "Ai / Tổ chức nào liên quan?",
      "what": "Chuyện gì đang xảy ra?",
      "when": "Thời điểm?",
      "where": "Ở đâu?",
      "why": "Nguyên nhân sâu xa?",
      "how": "Diễn biến chính?"
    }},
    "pr_lens": "Góc nhìn Truyền thông: Bài học PR, rủi ro khủng hoảng hoặc tác động tới ngành (2-3 câu).",
    "critical_thinking": "Phản biện & Nghi vấn: Chỉ ra điểm chưa rõ ràng, góc nhìn bị thiếu hoặc 1-2 câu hỏi phản biện cần đặt ra.",
    "source_name": "Tên nguồn báo",
    "source_url": "Link gốc chính xác từ dữ liệu đầu vào"
  }}
]
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }

    models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    last_error = ""

    # Thử tối đa 4 vòng nếu server Google báo quá tải (503) hoặc giới hạn lượt (429)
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
        print(f"Server Google đang bận, tự động đợi {wait_seconds} giây trước khi thử lại...")
        time.sleep(wait_seconds)

    raise Exception(f"Đã thử 4 vòng nhưng server Google vẫn quá tải. Chi tiết: {last_error}")

def main():
    if not GEMINI_API_KEY:
        raise ValueError("Chưa cấu hình GEMINI_API_KEY trong GitHub Secrets!")
    
    articles = fetch_rss_items()
    briefing = generate_briefing(articles)
    
    vn_time = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    output = {
        "updated_at": vn_time.strftime("%H:%M - %d/%m/%Y"),
        "news": briefing
    }
    
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("Đã cập nhật news.json thành công!")

if __name__ == "__main__":
    main()
