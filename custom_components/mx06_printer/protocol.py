"""MX06 raster protocol. Packet reference: Cat-Printer commander.py (CC0)."""
import asyncio
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TX_UUID = '0000ae01-0000-1000-8000-00805f9b34fb'
RX_UUID = '0000ae02-0000-1000-8000-00805f9b34fb'
MAX_ROWS = 2400

def packet(op, payload):
    if len(payload) > 255:
        raise ValueError('Payload too large')
    crc = 0
    for value in payload:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return b'\x51\x78' + bytes([op, 0]) + len(payload).to_bytes(2, 'little') + payload + bytes([crc, 255])

def render_text(text, font_size=23, bold=True, font_family='sans', italic=False,
                alignment='left', margin=12, line_spacing=5):
    if not text.strip() or len(text) > 4000:
        raise ValueError('Text must contain 1 to 4000 characters')
    if not 12 <= font_size <= 48 or not 0 <= margin <= 48 or not 0 <= line_spacing <= 24:
        raise ValueError('Invalid font size, margin or line spacing')
    families = {'sans':'DejaVuSans', 'serif':'DejaVuSerif', 'mono':'DejaVuSansMono'}
    if font_family not in families or alignment not in ('left','center','right'):
        raise ValueError('Invalid font family or alignment')
    style = ('Bold' if bold else '') + (('Italic' if font_family == 'serif' else 'Oblique') if italic else '')
    filename = families[font_family] + ('-' + style if style else '') + '.ttf'
    font = ImageFont.truetype(str(Path(__file__).parent / 'fonts' / filename), font_size)
    measure = ImageDraw.Draw(Image.new('L', (1, 1)))
    width = 384 - 2 * margin
    def ink_width(value):
        left, _, right, _ = measure.textbbox((0,0),value,font=font)
        return max(measure.textlength(value,font=font),right) - min(0,left)
    lines = []
    # Prefer word boundaries; split oversized words without losing characters.
    for paragraph in text.replace('\r\n', '\n').replace('\r', '\n').expandtabs(4).split('\n'):
        line = ''
        for char in paragraph:
            if ink_width(line + char) > width:
                split = line.rfind(' ')
                if split > 0:
                    lines.append(line[:split])
                    line = line[split + 1:] + char
                else:
                    lines.append(line)
                    line = char
            else:
                line += char
        lines.append(line)
    ascent, descent = font.getmetrics()
    line_height = ascent + descent + line_spacing
    height = max(1, 2 * margin + len(lines) * line_height)
    if height > MAX_ROWS:
        raise ValueError('Text is too long for one job; split it into shorter jobs')
    image = Image.new('L', (384, height), 255)
    draw = ImageDraw.Draw(image)
    for index, line in enumerate(lines):
        left, _, right, _ = draw.textbbox((0,0),line,font=font)
        ink = ink_width(line)
        offset = {'left':0,'center':(width-ink)/2,'right':width-ink}[alignment]
        draw.text((margin + offset - min(0,left), margin + index * line_height), line, font=font, fill=0)
    return image.point(lambda p: 255 if p >= 160 else 0).convert('1')

def make_job(image, energy=0x4800, feed_rows=128):
    if image.width != 384 or not 1 <= image.height <= MAX_ROWS:
        raise ValueError('Invalid raster dimensions')
    if not 0x2000 <= energy <= 0x6000:
        raise ValueError('Energy outside supported range')
    if not 0 <= feed_rows <= 256:
        raise ValueError('Feed must be 0 to 256 rows')
    commands = [packet(op, data) for op, data in [
        (0xa3,b'\0'), (0xa3,b'\0'), (0xa4,b'\x32'), (0xbd,b'\x20'),
        (0xaf,energy.to_bytes(2,'little')), (0xbe,b'\x01'), (0xa9,b'\0'),
        (0xa6,bytes.fromhex('aa551738445f5f5f44382c'))]]
    for y in range(image.height):
        row = bytes(sum((image.getpixel((x + bit, y)) == 0) << bit for bit in range(8)) for x in range(0,384,8))
        commands.append(packet(0xa2,row))
    commands.extend([packet(0xa6,bytes.fromhex('aa55170000000000000017')), packet(0xbd,b'\x08')])
    commands.extend([packet(0xa2,bytes(48))] * feed_rows)
    commands.append(packet(0xa3,b'\0'))
    return b''.join(commands)

class FlowControl:
    def __init__(self):
        self.ready = asyncio.Event()
        self.ready.set()
        self.buffer = bytearray()

    def notification(self, _sender, data):
        self.buffer.extend(data)
        while len(self.buffer) >= 8:
            start = self.buffer.find(b'\x51\x78')
            if start < 0:
                self.buffer[:] = self.buffer[-1:]
                return
            del self.buffer[:start]
            if len(self.buffer) < 8:
                return
            length = int.from_bytes(self.buffer[4:6], 'little')
            if length > 255:
                del self.buffer[:2]
                continue
            total = length + 8
            if len(self.buffer) < total:
                return
            frame = bytes(self.buffer[:total])
            del self.buffer[:total]
            if frame == bytes.fromhex('5178ae0101001070ff'):
                self.ready.clear()
            elif frame == bytes.fromhex('5178ae0101000000ff'):
                self.ready.set()

async def send_job(write, job, flow, chunk_size=200):
    if not 20 <= chunk_size <= 200:
        raise ValueError('Invalid BLE chunk size')
    for offset in range(0, len(job), chunk_size):
        await asyncio.wait_for(flow.ready.wait(), timeout=15)
        await write(job[offset:offset+chunk_size])
        await asyncio.sleep(0.02)
