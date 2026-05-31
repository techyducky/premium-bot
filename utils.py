import re, random, qrcode, io
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

DURATION_RE = re.compile(r"^(\d+)(s|min|h|d|mo|y)$")

def parse_duration(duration_str):
    m = DURATION_RE.match(duration_str)
    if not m:
        raise ValueError("Invalid duration")
    return int(m.group(1)), m.group(2)

def compute_expiry(from_dt, duration_str):
    val, unit = parse_duration(duration_str)
    if unit == "s": return from_dt + timedelta(seconds=val)
    if unit == "min": return from_dt + timedelta(minutes=val)
    if unit == "h": return from_dt + timedelta(hours=val)
    if unit == "d": return from_dt + timedelta(days=val)
    if unit == "mo": return from_dt + relativedelta(months=val)
    if unit == "y": return from_dt + relativedelta(years=val)

def generate_order_id(user_id, duration_str, shortname):
    rand = ''.join(random.choices('abcdef0123456789', k=6))
    return f"deals-{user_id}-{duration_str}-{shortname}-{rand}"

def make_upi_qr(upi_id, name, amount, order_id):
    uri = f"upi://pay?pa={upi_id}&pn={name}&am={amount}&tr={order_id}&cu=INR"
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    bio = io.BytesIO()
    img.save(bio, format='PNG')
    bio.seek(0)
    return bio, uri
