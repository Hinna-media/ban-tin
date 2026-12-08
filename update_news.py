import os
import json
import datetime
import requests
import feedparser

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# Danh sách nguồn tin RSS (Bạn có thể thêm/bớt link RSS tùy gu sau này)
RSS_FEEDS = [
    ("VnExpress - Tin nổi bật", "https://vnexpress.net/rss/tin-noi-bat.rss"),
    ("VnExpress - Số hóa & AI", "https://vnexpress.net/rss/so-hoa.rss"),
    ("VnExpress - Kinh doanh", "https://vnexpress.net/rss/kinh-doanh.rss"),
    ("Google News - Truyền thông & Thương hiệu", "https://news.google.com/rss/search?q=truy%E1%BB%81n+th%C3%B4ng+OR+th%C6%B0%C6%A1ng+hi%E1%BB%87u+OR+marketing&hl=vi&gl=VN&ceid=VN:vi"),
    ("The Verge - Tech & Culture", "https://www.theverge.com/rss/index.xml")
]

def fetch_rss_items():
    articles = []
    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:8]: # Lấy 8 tin mới nhất mỗi nguồn
                articles.append({
                    "source": source_name,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "summary": entry.get("summary", "")[:300]
                })
        except Exception as e:
            print(f"Lỗi đọc nguồn {source_name}: {e}")
    return articles

def generate_briefing(articles):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"""
Bạn là một biên tập viên tin tức thông minh hỗ trợ sinh viên ngành Truyền thông đa phương tiện tại Việt Nam.
Dưới đây là danh sách các tin tức thô mới nhất trong 24h qua:
{json.dumps(articles, ensure_ascii=False)}

Hãy chọn ra đúng 5 sự việc đáng chú ý nhất (ưu tiên các vụ đang có độ thảo luận cao, liên quan đến Truyền thông, Thương hiệu, Công nghệ/AI, Giải trí, Xã hội). Trong 5 tin đó, BẮT BUỘC có 1 tin thuộc nhóm "Phá bong bóng" (một vấn đề vĩ mô, chính trị, kinh tế hoặc xu hướng lạ nằm ngoài gu giải trí thông thường để mở rộng góc nhìn).

Trả về kết quả DƯỚI DẠNG JSON THUẦN TÚY (không bọc trong markdown ```json), là một mảng (array) gồm 5 object với cấu trúc chính xác sau:
[
  {{
    "id": "tin-1",
    "category": "Truyền thông | Công nghệ & AI | Thời sự | Thương hiệu | Phá bong bóng",
    "title": "Tiêu đề ngắn gọn, sắc sảo bằng tiếng Việt",
    "summary_5w1h": {{
      "who": "Ai / Tổ chức nào liên quan?",
      "what": "Chuyện gì đang xảy ra?",
      "when": "Thời điểm diễn ra?",
      "where": "Ở đâu?",
      "why": "Nguyên nhân sâu xa / Động cơ?",
      "how": "Diễn biến chính ra sao?"
    }},
    "pr_lens": "Góc nhìn Truyền thông: Bài học PR, rủi ro khủng hoảng hoặc tác động tới ngành truyền thông/thương hiệu (2-3 câu).",
    "critical_thinking": "Phản biện & Nghi vấn: Chỉ ra điểm chưa rõ ràng, góc nhìn bị thiếu, khả năng truyền thông định hướng hoặc 1-2 câu hỏi phản biện cần đặt ra trước khi tin hoàn toàn vào bản tin này.",
    "source_name": "Tên nguồn báo",
    "source_url": "Link gốc chính xác từ dữ liệu đầu vào"
  }}
]
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    
    response = requests.post(url, json=payload, timeout=60)
    response.raise_for_status()
    data = response.json()
    text_result = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text_result)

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
