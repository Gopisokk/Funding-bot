import json
import time
from groq import Groq
from config import GROQ_API_KEY, CONFIDENCE_THRESHOLD

client = Groq(api_key=GROQ_API_KEY)

def extract_startup_data(article):
    prompt = f"""
Extract ONLY the following JSON structure from the article.

{{
  "company_name": "string or null",
  "funding_amount": "string like '$5M' or null",
  "funding_round": "string like 'Series A' or null",
  "founder_names": ["list"] or [],
  "country": "India or US or null",
  "sector": "string or null",
  "linkedin_links": ["urls"] or [],
  "website": "url or null",
  "confidence": 0.0 to 1.0
}}

Rules:
- confidence = how clearly funding is mentioned (0.0 to 1.0).
- country must be only "India" or "US".
- return null for missing fields.

Data:
Title: {article['title']}
Country Tag: {article['country']}
Text: {article['text']}
"""
    retries = 3
    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            data = json.loads(content)
            
            if data.get("country") not in ["India", "US"]:
                data["country"] = article["country"]
                
            return data
        except json.JSONDecodeError as e:
            print(f"JSON Decode Error on attempt {attempt + 1}: {e}")
            time.sleep(5)
        except Exception as e:
            print(f"Error on attempt {attempt + 1}: {e}")
            time.sleep(10)
    
    return None

def process_articles(articles):
    results = []
    for article in articles:
        data = extract_startup_data(article)
        if data is None:
            continue
            
        confidence = data.get("confidence")
        if confidence is None or float(confidence) < CONFIDENCE_THRESHOLD:
            continue
            
        if not data.get("company_name"):
            continue
            
        results.append({
            "data": data,
            "source_url": article["url"]
        })
        time.sleep(1) # sleep between groq calls
    return results