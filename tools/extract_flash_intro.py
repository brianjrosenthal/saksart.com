#!/usr/bin/env python3
"""Extract the original Flash intro (pmwiki/uploads/Flash/saksart.swf) into www/intro/.

Writes the logo pieces and brush as PNGs, the embedded music as music.mp3, and the
frame-by-frame display list as timeline.js. www/intro/intro.js (hand-written) replays it
on a <canvas>. Needs ffmpeg (only to decode the brush JPEG and attach its alpha channel).
"""
import json, os, struct, subprocess, tempfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWF = os.path.join(ROOT, 'pmwiki/uploads/Flash/saksart.swf')
OUT = os.path.join(ROOT, 'www/intro')


class Bits:
    def __init__(self, b, byte=0):
        self.b, self.p = b, byte * 8

    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.b[self.p >> 3] >> (7 - (self.p & 7))) & 1)
            self.p += 1
        return v

    def s(self, n):
        v = self.u(n)
        return v - (1 << n) if n and v >> (n - 1) else v

    def align(self):
        self.p = (self.p + 7) & ~7

    def u16(self):
        v = self.u(16)
        return ((v & 255) << 8) | (v >> 8)

    def rect(self):          # -> xmin, xmax, ymin, ymax in px
        self.align(); n = self.u(5); v = [self.s(n) / 20 for _ in range(4)]; self.align()
        return v

    def matrix(self):        # -> canvas order [a, b, c, d, e, f]
        self.align(); a = d = 1.0; b = c = 0.0
        if self.u(1):
            n = self.u(5); a = self.s(n) / 65536; d = self.s(n) / 65536
        if self.u(1):
            n = self.u(5); b = self.s(n) / 65536; c = self.s(n) / 65536
        n = self.u(5); e = self.s(n) / 20; f = self.s(n) / 20; self.align()
        return [a, b, c, d, e, f]

    def cxform_alpha(self):  # -> alpha multiplier 0..1
        self.align(); has_add = self.u(1); has_mul = self.u(1); n = self.u(4); alpha = 1.0
        if has_mul:
            alpha = [self.s(n) for _ in range(4)][3] / 256
        if has_add:
            [self.s(n) for _ in range(4)]
        self.align()
        return alpha


def png(path, w, h, rgba_rows):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    raw = b''.join(b'\x00' + r for r in rgba_rows)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def unpremultiply(r, g, b, a):
    return bytes(min(255, v * 255 // a) if a else 0 for v in (r, g, b)) + bytes([a])


def main():
    os.makedirs(OUT, exist_ok=True)
    d = open(SWF, 'rb').read()
    body = zlib.decompress(d[8:]) if d[:3] == b'CWS' else d[8:]
    hdr = Bits(body); xmin, xmax, ymin, ymax = hdr.rect(); p = hdr.p >> 3
    fps = body[p + 1] + body[p] / 256; p += 4

    shapes, bitmaps, order = {}, {}, []     # shape id -> bounds ; bitmap id -> file
    live, frames, stop_at = {}, [], None    # depth -> entry
    while p < len(body):
        h = struct.unpack('<H', body[p:p + 2])[0]; p += 2
        code, ln = h >> 6, h & 63
        if ln == 63:
            ln = struct.unpack('<I', body[p:p + 4])[0]; p += 4
        t = body[p:p + ln]; p += ln
        if code == 0:
            break
        elif code == 1:                                         # ShowFrame
            frames.append([dict(depth=k, **v) for k, v in sorted(live.items())])
        elif code == 2:                                         # DefineShape (rectangles only here)
            sid = struct.unpack('<H', t[:2])[0]
            shapes[sid] = Bits(t, 2).rect(); order.append(('shape', sid))
        elif code in (20, 36):                                  # DefineBitsLossless[2], 8-bit palette
            cid, fmt, w, hgt = struct.unpack('<HBHH', t[:7]); assert fmt == 3
            ncol = t[7] + 1; raw = zlib.decompress(t[8:]); bpp = 4 if code == 36 else 3
            pal = [raw[i * bpp:i * bpp + bpp] for i in range(ncol)]; pix = raw[ncol * bpp:]; stride = (w + 3) & ~3
            pal = [unpremultiply(*c) if bpp == 4 else bytes(c) + b'\xff' for c in pal]
            png(os.path.join(OUT, f'piece{cid}.png'), w, hgt,
                [b''.join(pal[pix[y * stride + x]] for x in range(w)) for y in range(hgt)])
            bitmaps[cid] = f'piece{cid}.png'; order.append(('bitmap', cid))
        elif code == 35:                                        # DefineBitsJPEG3: the brush
            cid, alpha_off = struct.unpack('<HI', t[:6])
            jpg = t[6:6 + alpha_off].replace(b'\xff\xd9\xff\xd8', b''); alpha = zlib.decompress(t[6 + alpha_off:])
            with tempfile.TemporaryDirectory() as tmp:
                jp, ap = os.path.join(tmp, 'b.jpg'), os.path.join(tmp, 'a.raw')
                open(jp, 'wb').write(jpg); open(ap, 'wb').write(alpha)
                size = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height', '-of',
                                       'csv=p=0:s=x', jp], capture_output=True, text=True, check=True).stdout.strip()
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', jp, '-f', 'rawvideo', '-pix_fmt', 'gray',
                                '-s', size, '-i', ap, '-filter_complex', '[0][1]alphamerge,format=rgba',
                                '-frames:v', '1', os.path.join(OUT, 'brush.png')], check=True)
            bitmaps[cid] = 'brush.png'; order.append(('bitmap', cid))
        elif code == 14:                                        # DefineSound (MP3; skip 2-byte seek count)
            assert t[2] >> 4 == 2
            open(os.path.join(OUT, 'music.mp3'), 'wb').write(t[9:])
        elif code == 12 and t[:1] == b'\x07':                   # DoAction: stop()
            stop_at = len(frames)
        elif code == 26:                                        # PlaceObject2
            fl = t[0]; depth = struct.unpack('<H', t[1:3])[0]; r = Bits(t, 3)
            e = dict(live.get(depth, {})) if fl & 1 else {'m': [1, 0, 0, 1, 0, 0], 'alpha': 1.0, 'clip': 0}
            if fl & 2: e['char'] = r.u16()
            if fl & 4: e['m'] = r.matrix()
            if fl & 8: e['alpha'] = r.cxform_alpha()
            if fl & 16: r.u16()
            if fl & 64: e['clip'] = r.u16()
            live[depth] = e
        elif code == 28:                                        # RemoveObject2
            live.pop(struct.unpack('<H', t[:2])[0], None)

    # each bitmap is immediately followed by the rectangle shape that displays it
    chars = {}
    for (k1, bid), (k2, sid) in zip(order, order[1:]):
        if k1 == 'bitmap' and k2 == 'shape':
            x0, x1, y0, y1 = shapes[sid]
            chars[sid] = dict(img=bitmaps[bid], x=x0, y=y0, w=round(x1 - x0, 2), h=round(y1 - y0, 2))
    for sid, (x0, x1, y0, y1) in shapes.items():
        chars.setdefault(sid, dict(x=x0, y=y0, w=round(x1 - x0, 2), h=round(y1 - y0, 2)))   # plain rect (mask)

    frames = frames[:stop_at + 1]
    out = dict(width=xmax - xmin, height=ymax - ymin, fps=fps, chars=chars,
               frames=[[[e['depth'], e['char'], [round(v, 4) for v in e['m']], round(e['alpha'], 3), e['clip']]
                        for e in f] for f in frames])
    open(os.path.join(OUT, 'timeline.js'), 'w').write(
        '// Generated by tools/extract_flash_intro.py from the original saksart.swf. Do not edit.\n'
        '// frames[i] = [[depth, char, [a,b,c,d,e,f], alpha, clipDepth], ...]\n'
        'window.SAKS_INTRO = ' + json.dumps(out, separators=(',', ':')) + ';\n')
    print(f'{len(frames)} frames at {fps} fps, stage {out["width"]}x{out["height"]}, chars {sorted(chars)}')


if __name__ == '__main__':
    main()
