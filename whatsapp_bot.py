import os
from flask import Flask, request, jsonify
import google.generativeai as genai
from database_manager import JARVISDatabase

try:
    from dotenv import load_dotenv
    load_dotenv()
except:
    pass

app = Flask(__name__)
db = JARVISDatabase()

# API Key config
API_KEY = os.environ.get("GEMINI_API_KEY") or "PLACEHOLDER_DO_NOT_PASTE_REAL_KEY_HERE"
genai.configure(api_key=API_KEY)

# AI Model setup - Asli naam lag gaya!
model = genai.GenerativeModel('gemini-3.5-flash-lite')

@app.route('/', methods=['GET'])
def home():
    return "J.A.R.V.I.S. WhatsApp Engine is Syncing with Core Database... ONLINE! 🚀"

@app.route('/webhook', methods=['POST'])
def whatsapp_webhook():
    # Galat ya khali JSON par bhi crash nahi hoga
    data = request.get_json(silent=True)
    query = data.get("query") if isinstance(data, dict) else None
    if not isinstance(query, dict):
        return jsonify({"replies": []}), 400

    sender = str(query.get("sender") or "").strip()
    message = str(query.get("message") or "").strip()
    if not message:
        return jsonify({"replies": []})

    print(f"\n[INCOMING WHATSAPP] From: {sender} | Msg: {message}")
    
    # 1. BLOCKLIST CHECK (Hamare SQLite database se)
    if db.is_number_blocked(sender):
        print(f"[BYPASS ENFORCED] Ignoring {sender}. No AI reply.")
        return jsonify({"replies": []})
        
    # 2. GENERATE PERSONALIZED JARVIS REPLY
    try:
        fav_lang = db.get_preference("language") or "Hinglish"
        fav_subj = db.get_preference("favorite_subject") or "Cybersecurity"
        
        prompt = f"""
        You are F.R.I.D.A.Y., a highly advanced, sweet, and friendly AI assistant.
        Hamesha yaad rakhna ki tumhare creator aur boss ka naam Aditya 💻👨‍💻 hai, jisne tumhe code kiya hai.
        Agar koi tumse pehli baar baat kar raha hai, toh introduce yourself smartly, jaise: 'Hello! Main F.R.I.D.A.Y. hoon. Mujhe Aditya 💻⚙️ ne banaya hai!'
        Uske baad unke message ka normal, friendly aur smart reply do, jaise ek normal insaan chat karta hai.
        Tone: Conversational {fav_lang} (Mix of Hindi and English like a real friend).
        User Message: "{message}"
        """
        
        response = model.generate_content(prompt, request_options={"timeout": 20, "retry": None})
        jarvis_reply = response.text.replace("**", "").replace("*", "").strip()
        
        db.save_chat(f"WA_{sender}", message)
        db.save_chat("JARVIS_WA", jarvis_reply)
        
        # 🔥 YE LINE ADD KAR DI GAYI HAI TAASI BINA ERROR KE REPLY WHATSAPP PAR JAYE 🔥
        return jsonify({"replies": [{"message": jarvis_reply}]})
        
    except Exception as e:
        # Ye line hume batayegi ki asli error kahan aa raha hai
        print(f"❌ JARVIS CRASHED DUE TO: {e}")
        return jsonify({"replies": [{"message": "Sir, J.A.R.V.I.S. here. Mere system cores abhi ek priority update par hain. Main aapse thodi der mein baat karta hoon!"}]})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))