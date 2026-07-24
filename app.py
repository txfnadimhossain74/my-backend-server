from flask import Flask, request, jsonify
from flask_cors import CORS
import imaplib
import email
from email.header import decode_header
import email.utils
import re

app = Flask(__name__)
CORS(app) # Netlify থেকে রিকোয়েস্ট এক্সেপ্ট করার জন্য

# কানেকশন সেভ রাখার জন্য
active_connections = {}

def extract_otp(text):
    match = re.search(r'\b\d{4,8}\b', str(text))
    return match.group(0) if match else None

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = data.get('email')
    pwd = data.get('password')
    try:
        conn = imaplib.IMAP4_SSL("imap.gmail.com")
        conn.login(user, pwd)
        active_connections[user] = conn
        return jsonify({"status": "success", "message": "Logged in successfully"})
    except Exception as e:
        return jsonify({"status": "error", "message": "Invalid credentials"}), 401

@app.route('/api/fetch', methods=['POST'])
def fetch_emails():
    data = request.json
    user = data.get('email')
    pwd = data.get('password')
    
    # যদি কানেকশন ডিসকানেক্ট হয়ে যায়, আবার লগিন করবে
    if user not in active_connections:
        try:
            conn = imaplib.IMAP4_SSL("imap.gmail.com")
            conn.login(user, pwd)
            active_connections[user] = conn
        except:
            return jsonify({"status": "error", "message": "Login failed"}), 401
            
    conn = active_connections[user]
    try:
        conn.select("INBOX")
        status, messages = conn.search(None, "ALL")
        mail_ids = messages[0].split()[-8:] # সর্বশেষ ৮টি মেইল
        
        parsed_emails = []
        for i in reversed(mail_ids):
            res, msg_data = conn.fetch(i, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM)])")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    
                    subject = "No Subject"
                    if msg["Subject"]:
                        subj, encoding = decode_header(msg["Subject"])[0]
                        if isinstance(subj, bytes):
                            subject = subj.decode(encoding if encoding else "utf-8", errors="ignore")
                        else:
                            subject = subj
                    
                    sender = msg.get("From", "Unknown")
                    sender_name, sender_email = email.utils.parseaddr(sender)
                    sender_name = sender_name if sender_name else sender_email.split('@')[0]
                    
                    otp = extract_otp(subject)
                    parsed_emails.append({
                        "id": i.decode(), 
                        "sender": sender_name, 
                        "subject": subject, 
                        "otp": otp
                    })
                    
        return jsonify({"status": "success", "data": parsed_emails})
    except Exception as e:
        active_connections.pop(user, None)
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/')
def home():
    return "Pro OTP Monitor Backend is Running!"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
