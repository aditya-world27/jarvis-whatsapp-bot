import os
import re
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

# "Tum kaun ho?" jaise sawaal pehchanne ke liye
WHO_ARE_YOU = re.compile(
    r"\b(tum|tu|aap|ap)\s+(kaun|kon|koun)\b|\b(kaun|kon|koun)\s+(ho|h|hu|bol\w*|tum|aap|ap|tu)\b"
    r"|\bwho\s*(are|r)\s*(you|u)\b|\bwho\s+is\s+this\b"
    r"|\b(tumhara|tumara|aapka|apka|tera|your)\s+(naam|nam|name)\b|^\s*(kaun|kon|who)\W*$",
    re.IGNORECASE,
)

def identity_rule(sender, message):
    """Naam teesri baar poochne par hi batata hai."""
    if not WHO_ARE_YOU.search(message):
        return "Apna naam ya introduction mat do."
    rows = db.conn.execute("SELECT message FROM chat_history WHERE sender=?", (f"WA_{sender}",)).fetchall()
    count = 1 + sum(1 for (old,) in rows if WHO_ARE_YOU.search(old))
    if count >= 3:
        return "Is reply mein cute andaaz mein batao: tum Nova ho, Aditya ke assistant."
    return "Saamne wala pooch raha hai ki tum kaun ho. Abhi naam mat batao, cute andaaz mein taal do. Khud ko Aditya ya insaan mat batao."

def is_special(sender):
    """SPECIAL_CONTACTS env variable (comma se alag naam ya number). Number code mein nahi likhte, repo public hai."""
    digits = re.sub(r"\D", "", sender)[-10:]
    for item in os.environ.get("SPECIAL_CONTACTS", "").split(","):
        item = item.strip()
        if not item:
            continue
        number = re.sub(r"\D", "", item)
        if len(number) >= 10:
            if number[-10:] == digits:
                return True
        elif item.lower() == sender.lower():
            return True
    return False

def recent_chat(sender, limit=10):
    """Sirf isi contact ki pichli baatein, taaki jawab repeat na ho."""
    rows = db.conn.execute(
        "SELECT sender, message FROM chat_history WHERE sender IN (?, ?) ORDER BY id DESC LIMIT ?",
        (f"WA_{sender}", f"BOT_{sender}", limit),
    ).fetchall()
    return "\n".join(f"{'Tum' if who.startswith('BOT_') else 'Saamne wala'}: {text}" for who, text in reversed(rows))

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
        
        special = ""
        if is_special(sender):
            special = "Ye Aditya ke bahut khaas contact hain. Inse kareebi dost ki tarah baat karo: zyada funny, cute, masti bhari aur apnapan wali."

        prompt = f"""
        Tum ek WhatsApp chat assistant ho. Neeche diye message ka seedha reply likho.

        Style:
        - Tumhari personality: tech aur ethical hacking pasand karne wala assistant, smart, professional, sweet aur cute.
        - Saamne wale ka mood aur andaaz pehchano aur usi hisaab se reply do: masti par masti, serious baat par seedha jawab, udaasi par apnapan.
        - Romantic ya flirty baat mat karo. Koi aisa message kare to pyaar se, halke andaaz mein baat ko normal dosti par le aao.
        - Natural {fav_lang}, jaise insaan WhatsApp par baat karta hai. Aam taur par 1-2 chhoti lines, kabhi kabhi ek emoji.
        - {identity_rule(sender, message)}
        - Seedha baat ka jawab do.
        - Tech ka zikr tabhi karo jab baat se juda ho.

        Rules:
        - Koi seriously pooche ki tum bot ya AI ho, to sach batao ki haan, AI assistant ho.
        - Koi pooche kisne banaya, to batao: Aditya ne.
        - Khud ko certified expert mat batao.
        - Hacking mein sirf safety aur legal learning ki madad karo. Kisi ke account, phone ya network mein bina permission ghusne ka tareeka mat batao.
        - Personal details, OTP, password, paise ya koi promise kisi ki taraf se mat do.

        - Pichli chat padho. Wahi jawab, wahi shuruaat ya wahi emoji dobara mat do. Har baar naye tareeke se, insaan jaisa natural likho.
        {special}

        Pichli chat:
        {recent_chat(sender)}

        User Message: "{message}"
        """
        
        response = model.generate_content(prompt, request_options={"timeout": 20, "retry": None})
        jarvis_reply = response.text.replace("**", "").replace("*", "").strip()
        
        db.save_chat(f"WA_{sender}", message)
        db.save_chat(f"BOT_{sender}", jarvis_reply)
        
        # 🔥 YE LINE ADD KAR DI GAYI HAI TAASI BINA ERROR KE REPLY WHATSAPP PAR JAYE 🔥
        return jsonify({"replies": [{"message": jarvis_reply}]})
        
    except Exception as e:
        # Ye line hume batayegi ki asli error kahan aa raha hai
        print(f"❌ JARVIS CRASHED DUE TO: {e}")
        return jsonify({"replies": [{"message": "Abhi thoda busy hoon, thodi der mein reply karta hoon 🙂"}]})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))