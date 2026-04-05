import sys
import smtplib
import httpx
from src.config import (
    SMTP_SERVER, 
    SMTP_PORT, 
    GMAIL_ADDRESS, 
    GMAIL_APP_PASSWORD,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    LLM_MODEL
)

def test_gmail():
    print(f"Testing Gmail SMTP ({SMTP_SERVER}:{SMTP_PORT}) for {GMAIL_ADDRESS}...")
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        return False, "GMAIL_ADDRESS or GMAIL_APP_PASSWORD is not set in .env"
    
    try:
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=10)
        server.starttls()
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.quit()
        return True, "Authentication successful! (App Password works)"
    except Exception as e:
        return False, f"Failed: {e}"

def test_openrouter():
    print(f"Testing OpenRouter API with model: {LLM_MODEL}...")
    if not OPENROUTER_API_KEY:
        return False, "OPENROUTER_API_KEY is not set in .env"
        
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": "Just reply with the word OK."}],
        "max_tokens": 10
    }
    try:
        resp = httpx.post(f"{OPENROUTER_BASE_URL}/chat/completions", headers=headers, json=payload, timeout=15.0)
        if resp.status_code == 200:
            content = resp.json()['choices'][0]['message']['content'].strip()
            return True, f"Success! Model replied: '{content}'"
        else:
            return False, f"HTTP {resp.status_code}: {resp.text}"
    except Exception as e:
        return False, f"Request failed: {e}"

if __name__ == "__main__":
    print("=== Configuration Checker ===")
    
    gmail_ok, gmail_msg = test_gmail()
    print(f"Gmail result: {'PASS' if gmail_ok else 'FAIL'} - {gmail_msg}\n")
    
    or_ok, or_msg = test_openrouter()
    print(f"OpenRouter result: {'PASS' if or_ok else 'FAIL'} - {or_msg}\n")
    
    if not (gmail_ok and or_ok):
        sys.exit(1)
    else:
        sys.exit(0)
