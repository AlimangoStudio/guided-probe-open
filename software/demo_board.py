"""A drawn, generic USB-C wall charger board for the photo-to-probe demo.

It is a simple synthetic drawing made with Pillow, not a photograph and not any
real product. The drawing is deterministic so tests and screenshots repeat.
"""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 800

# Normalized probe locations on the drawing (x, y in 0..1 of the image).
ANCHORS = {
    'fuse_left': (190/W, 250/H), 'fuse_right': (330/W, 250/H),
    'bridge_ac': (452/W, 196/H), 'bridge_plus': (548/W, 196/H),
    'cap_plus': (240/W, 552/H), 'cap_minus': (420/W, 552/H),
    'switch_drain': (688/W, 302/H), 'switch_source': (752/W, 302/H),
    'vbus': (1056/W, 330/H), 'gnd': (1056/W, 470/H),
}


def _pad(d, x, y, r=11):
    d.ellipse((x-r, y-r, x+r, y+r), fill=(206, 196, 150), outline=(120, 110, 80), width=2)


def draw_charger_board():
    img = Image.new('RGB', (W, H), (24, 30, 36))
    d = ImageDraw.Draw(img)
    try:
        d.font = ImageFont.load_default(size=20)
    except TypeError:  # older Pillow: bitmap font only
        pass
    # Board
    d.rounded_rectangle((60, 60, 1140, 740), 28, fill=(28, 96, 62), outline=(16, 60, 38), width=6)
    for x in range(90, 1120, 60):
        d.line((x, 80, x, 720), fill=(32, 104, 68), width=1)
    # Copper tracks (lighter green)
    track = (58, 140, 92)
    for seg in [((120, 250), (190, 250)), ((330, 250), (452, 250)), ((452, 250), (452, 196)),
                ((548, 196), (548, 400)), ((548, 400), (240, 400)), ((240, 400), (240, 552)),
                ((420, 552), (752, 552)), ((752, 552), (752, 302)), ((688, 302), (688, 240)),
                ((688, 240), (840, 240)), ((960, 330), (1056, 330)), ((960, 470), (1056, 470))]:
        d.line(seg, fill=track, width=10)
    # AC input pads
    for y, t in ((220, 'L'), (290, 'N')):
        _pad(d, 120, y, 14); d.text((92, y-8), t, fill=(240, 240, 240))
    d.text((84, 320), 'AC IN', fill=(240, 240, 240))
    # Fuse F1: small glass tube with metal end caps
    d.rounded_rectangle((210, 232, 310, 268), 10, fill=(200, 220, 230), outline=(90, 110, 120), width=2)
    d.line((220, 250, 300, 250), fill=(120, 120, 120), width=2)
    d.rectangle((196, 232, 214, 268), fill=(180, 180, 186)); d.rectangle((306, 232, 324, 268), fill=(180, 180, 186))
    _pad(d, 190, 250); _pad(d, 330, 250)
    d.text((248, 200), 'F1', fill=(255, 255, 255))
    # Bridge rectifier BD1: black square, four legs marked ~ + - ~
    d.rectangle((430, 120, 570, 180), fill=(20, 20, 22), outline=(70, 70, 70), width=2)
    d.text((478, 140), 'BD1', fill=(230, 230, 230))
    for x, t in ((452, '~'), (548, '+'), (500, '-'), (404, '~')):
        if x == 404:
            x = 596
        _pad(d, x, 196, 10); d.text((x-4, 212), t, fill=(255, 255, 255))
    # Big electrolytic capacitor C1 lying on its side, two legs into pads
    d.rounded_rectangle((210, 440, 450, 520), 30, fill=(40, 60, 150), outline=(20, 30, 80), width=3)
    d.rectangle((410, 440, 432, 520), fill=(200, 200, 210))  # minus stripe
    for i in range(4):
        d.text((416, 452+i*16), '-', fill=(20, 20, 40))
    d.text((280, 468), 'C1  400V', fill=(240, 240, 255))
    d.line((240, 520, 240, 552), fill=(190, 190, 190), width=4); d.line((420, 520, 420, 552), fill=(190, 190, 190), width=4)
    _pad(d, 240, 552); _pad(d, 420, 552)
    d.text((228, 570), '+', fill=(255, 255, 255)); d.text((414, 570), '-', fill=(255, 255, 255))
    # Primary switch Q1 (three-leg package): G D S
    d.rectangle((640, 210, 800, 280), fill=(30, 30, 34), outline=(80, 80, 80), width=2)
    d.text((700, 236), 'Q1', fill=(230, 230, 230))
    for x, t in ((624, 'G'), (688, 'D'), (752, 'S')):
        _pad(d, x, 302, 10); d.text((x-4, 318), t, fill=(255, 255, 255))
    # Transformer T1: yellow taped block
    d.rectangle((820, 380, 960, 560), fill=(222, 196, 60), outline=(150, 120, 30), width=3)
    d.text((872, 462), 'T1', fill=(60, 50, 10))
    # Small parts
    for x, y in ((600, 420), (640, 440), (680, 420), (600, 480), (680, 500)):
        d.rectangle((x, y, x+24, y+12), fill=(60, 50, 40))
    d.rectangle((580, 600, 680, 660), fill=(18, 18, 20)); d.text((612, 622), 'U1', fill=(220, 220, 220))
    # USB-C connector J2 and its test pads
    d.rectangle((1080, 340, 1140, 460), fill=(170, 170, 178), outline=(110, 110, 118), width=3)
    d.text((1094, 380), 'J2', fill=(30, 30, 30)); d.text((1000, 396), 'USB-C', fill=(255, 255, 255))
    _pad(d, 1056, 330, 12); _pad(d, 1056, 470, 12)
    d.text((996, 300), 'VBUS', fill=(255, 255, 255)); d.text((1004, 490), 'GND', fill=(255, 255, 255))
    # Honest label on the drawing itself
    d.text((90, 700), 'SYNTHETIC DEMO DRAWING - GENERIC USB-C CHARGER LAYOUT - NOT A REAL PRODUCT', fill=(230, 240, 230))
    out = BytesIO(); img.save(out, format='PNG')
    return out.getvalue()


if __name__ == '__main__':
    import sys
    from pathlib import Path
    Path(sys.argv[1] if len(sys.argv) > 1 else 'demo-charger-board.png').write_bytes(draw_charger_board())
