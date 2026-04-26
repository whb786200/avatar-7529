import sys

path = r"C:\Robots\7529\im_integration\lark_bot.py.bak"
with open(path, "rb") as f:
    content_bytes = f.read()

# Find line 120 boundaries
lines_bytes = content_bytes.split(b"\n")
line120 = lines_bytes[119]
sys.stdout.buffer.write(b"Line 120 hex: " + line120.hex().encode() + b"\n")
sys.stdout.buffer.write(b"Line 120 len: " + str(len(line120)).encode() + b"\n")

# Try decode as GBK
try:
    decoded_gbk = line120.decode("gbk")
    sys.stdout.buffer.write(("Line 120 as GBK: " + repr(decoded_gbk)[:200] + "\n").encode("utf-8"))
except:
    sys.stdout.buffer.write(b"GBK decode failed\n")
