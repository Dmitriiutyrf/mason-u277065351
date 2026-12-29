import imaplib, email, sys, io, re, os
from email.header import decode_header
from email.utils import parsedate_to_datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

USER = 'ohrana.krs@mail.ru'
PWD = 'CdlkP8ClN4469MJTD37W'

def dec(s):
    if not s: return ''
    parts = decode_header(s)
    out = ''
    for txt, enc in parts:
        if isinstance(txt, bytes):
            try: out += txt.decode(enc or 'utf-8', errors='replace')
            except: out += txt.decode('utf-8', errors='replace')
        else:
            out += txt
    return out

def body_text(msg):
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            disp = str(part.get('Content-Disposition') or '')
            if ct == 'text/plain' and 'attachment' not in disp:
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='replace')
                except: pass
        for part in msg.walk():
            if part.get_content_type() == 'text/html':
                try:
                    h = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='replace')
                    return re.sub(r'<[^>]+>', ' ', h)
                except: pass
        return ''
    try:
        return msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', errors='replace')
    except:
        return str(msg.get_payload())[:2000]

M = imaplib.IMAP4_SSL('imap.mail.ru', 993)
M.login(USER, PWD)
M.select('INBOX')
typ, data = M.search(None, 'ALL')
ids = data[0].split()
print('TOTAL', len(ids))
latest = ids[-7:]
for mid in reversed(latest):
    typ, msgdata = M.fetch(mid, '(RFC822)')
    raw = msgdata[0][1]
    msg = email.message_from_bytes(raw)
    frm = dec(msg.get('From'))
    subj = dec(msg.get('Subject'))
    date = msg.get('Date')
    try:
        dt = parsedate_to_datetime(date).strftime('%d.%m.%Y %H:%M')
    except:
        dt = str(date)
    body = body_text(msg)
    body = re.sub(r'\s+', ' ', body).strip()[:600]
    print('=' * 60)
    print('FROM:', frm)
    print('SUBJ:', subj)
    print('DATE:', dt)
    print('BODY:', body[:600])
M.logout()
