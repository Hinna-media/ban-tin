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

def call_gemini_json(prompt, max_attempts=5):
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    last_error = ""

    for attempt in range(1, max_attempts + 1):
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            try:
                response = requests.post(url, json=payload, timeout=90)
                if response.status_code == 200:
                    data = response.json()
                    text_result = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text_result.startswith("```"):
                        text_result = text_result.strip("`").replace("json\n", "", 1).strip()
                    return json.loads(text_result)
                else:
                    last_error = f"{model} -> {response.status_code}"
                    print(f"[Vòng {attempt}] {last_error}, thử tiếp...")
            except Exception as e:
                last_error = f"{model} -> {e}"
                print(last_error)
            time.sleep(3)

        wait_seconds = min(attempt * 12, 45)
        print(f"Server Google bận, đợi {wait_seconds} giây...")
        time.sleep(wait_seconds)

    raise Exception(f"Gọi Gemini thất bại sau {max_attempts} vòng: {last_error}")

def select_top_stories(articles):
    prompt = f"""
Bạn là Tổng biên tập chọn tin cho Hinna — sinh viên ngành Truyền thông đa phương tiện.
Danh sách các tin mới nhất:
{json.dumps(articles, ensure_ascii=False)}

BẮT BUỘC chọn ra ĐÚNG 5 sự việc/chủ đề khác nhau (không được ít hơn 5). Ưu tiên Truyền thông, Thương hiệu, Công nghệ/AI, Văn hóa/Giải trí và bắt buộc có 1 chủ đề thuộc nhóm "Phá bong bóng" (kinh tế vĩ mô, chính sách hoặc xu hướng xã hội).
Với mỗi chủ đề, gom 2 đến 3 bài báo liên quan nhất trong danh sách trên.

Trả về JSON THUẦN TÚY dạng mảng gồm ĐÚNG 5 object:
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
    result = call_gemini_json(prompt)
    if isinstance(result, dict) and "topics" in result:
        return result["topics"][:5]
    return result[:5] if isinstance(result, list) else []

def write_single_article(topic_data, index_num):
    """Biên tập chuyên sâu từng bài một để đảm bảo đủ 5 bài đầy đặn, không bị cắt xén."""
    prompt = f"""
Bạn là Giám đốc Chiến lược Truyền thông viết bài phân tích chuyên sâu số {index_num}/5 dành riêng cho Hinna — sinh viên ngành Truyền thông đa phương tiện tại Việt Nam.

Dữ liệu toàn văn của chủ đề này từ các nguồn báo:
{json.dumps(topic_data, ensure_ascii=False)}

QUY TẮC BẮT BUỘC:
1. KHÔNG CHÈN TIẾNG ANH THỪA: Tuyệt đối không viết từ tiếng Việt rồi mở ngoặc giải thích bằng tiếng Anh đồng nghĩa. Chỉ dùng thuật ngữ tiếng Anh chuyên ngành thật sự cần thiết (PR, KPI, AI, Data Center).
2. CHIỀU SÂU NỘI DUNG:
   - "deep_dive": Viết 3 đoạn văn mạch lạc (ngăn cách bằng \\n\\n, tổng ~300-400 chữ) kể rõ bối cảnh, diễn biến, số liệu thực tế và nút thắt vấn đề.
   - "key_quotes": Trích 1 câu nói nguyên văn hoặc luận điểm đắt giá nhất (dưới 45 chữ).
   - "core_message": Phân tích rõ mục đích bài viết và thông điệp cốt lõi mà truyền thông/chủ thể muốn truyền tải (3-4 câu sắc sảo).
   - "pr_lens": Bài học chiến lược PR, quản trị danh tiếng hoặc rủi ro khủng hoảng (3 câu).
   - "critical_thinking": Điểm mâu thuẫn giữa các nguồn, góc khuất bị bỏ qua hoặc 2 câu hỏi phản biện sắc bén (3 câu).

Trả về JSON THUẦN TÚY gồm 1 object duy nhất:
{{
  "id": "tin-{index_num}",
  "category": "{topic_data.get('category', 'Điểm tin')}",
  "title": "Tiêu đề báo chí sắc sảo bằng tiếng Việt",
  "image_url": "{topic_data.get('best_image', '')}",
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
    {{"name": "Tên nguồn 1", "url": "Link gốc 1"}}
  ]
}}
"""
    article = call_gemini_json(prompt)
    if isinstance(article, list) and len(article) > 0:
        article = article[0]
    if not article.get("image_url") or not str(article.get("image_url")).startswith("http"):
        article["image_url"] = topic_data.get("best_image", FALLBACK_IMAGES["Truyền thông"])
    if not article.get("sources"):
        article["sources"] = [
            {"name": a.get("source", "Nguồn báo"), "url": a.get("link", "")}
            for a in topic_data.get("articles", []) if a.get("link")
        ]
    return article

def generate_morning_note(titles):
    prompt = f"""
Viết lời nhắn buổi sáng ngắn gọn dành riêng cho "Meo Meo" (tuyệt đối chỉ dùng tên Meo Meo, không ghép tên Hinna vào cùng chỗ) dựa trên không khí 5 tin tức hôm nay: {json.dumps(titles, ensure_ascii=False)}.
Trả về JSON THUẦN TÚY:
{{
  "greeting_title": "Dear Meo Meo,",
  "daily_quote": "Lời nhắn buổi sáng + 1 câu quote truyền cảm hứng về tư duy truyền thông và phản biện (2 câu, không mở ngoặc tiếng Anh thừa)."
}}
"""
    try:
        res = call_gemini_json(prompt, max_attempts=3)
        return res.get("greeting_title", "Dear Meo Meo,"), res.get("daily_quote", "Đọc sâu để thấy bản chất, đặt nghi vấn để giữ vững lập trường.")
    except Exception:
        return "Dear Meo Meo,", "Đọc sâu để thấy bản chất, đặt nghi vấn để giữ vững lập trường."

def main():
    if not GEMINI_API_KEY:
        raise ValueError("Chưa cấu hình GEMINI_API_KEY!")

    print("1. Đang quét tin từ các nguồn RSS...")
    raw_articles = fetch_rss_items()

    print("2. Đang lọc 5 chủ đề trọng tâm...")
    topics = select_top_stories(raw_articles)
    print(f"Đã chọn được {len(topics)} chủ đề.")

    final_articles = []
    for idx, topic in enumerate(topics, start=1):
        print(f"3.{idx}. Đang đọc toàn văn và biên tập bài {idx}/{len(topics)}...")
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

        topic_payload = {
            "category": cat,
            "topic_hint": topic.get("topic_hint", ""),
            "best_image": best_image,
            "articles": full_articles_data
        }

        try:
            written_article = write_single_article(topic_payload, idx)
            final_articles.append(written_article)
            time.sleep(2)
        except Exception as e:
            print(f"Bỏ qua bài {idx} do lỗi tạm thời: {e}")

    if not final_articles:
        raise Exception("Không tạo được bài viết nào trong lần chạy này.")

    greeting_title, daily_quote = generate_morning_note([a.get("title", "") for a in final_articles])

    vn_time = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    updated_str = vn_time.strftime("%H:%M - %d/%m/%Y")

    new_edition = {
        "id": vn_time.strftime("%Y%m%d_%H%M"),
        "label": vn_time.strftime("%d/%m/%Y (%H:%M)"),
        "updated_at": updated_str,
        "greeting_title": greeting_title,
        "daily_quote": daily_quote,
        "news": final_articles
    }

    # Đọc lại lịch sử các số báo cũ để lưu trữ (giữ tối đa 5 số gần nhất)
    past_editions = []
    if os.path.exists("news.json"):
        try:
            with open("news.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                if isinstance(old_data.get("editions"), list):
                    past_editions = old_data["editions"]
                elif isinstance(old_data.get("news"), list) and len(old_data["news"]) > 0:
                    past_editions = [{
                        "id": "prev",
                        "label": old_data.get("updated_at", "Số trước"),
                        "updated_at": old_data.get("updated_at", ""),
                        "greeting_title": old_data.get("greeting_title", "Dear Meo Meo,"),
                        "daily_quote": old_data.get("daily_quote", ""),
                        "news": old_data["news"]
                    }]
        except Exception:
            pass

    all_editions = [new_edition] + past_editions[:4]

    output = {
        "updated_at": updated_str,
        "greeting_title": greeting_title,
        "daily_quote": daily_quote,
        "news": final_articles,
        "editions": all_editions
    }

    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Hoàn tất cập nhật {len(final_articles)} bài viết (Lưu trữ {len(all_editions)} số báo)!")

if __name__ == "__main__":
    main()
