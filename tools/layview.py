"""Render a sprite layout with given sheets: python -X utf8 tools/layview.py LAYOUT OUT.png SHEET0 SHEET1 ..."""
import os, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout, sgtx  # noqa: E402

def render(lay, sheets):
    scr = Image.new("RGBA", (640, 448), (0, 0, 0, 255))
    for d in layout.records(lay):
        if d["sheet"] >= len(sheets) or sheets[d["sheet"]] is None or d["sw"] == 0:
            continue
        sh = sheets[d["sheet"]]
        part = sh.crop((d["u"], d["v"], d["u"] + d["sw"], d["v"] + d["sh"]))
        if (d["dw"], d["dh"]) != (d["sw"], d["sh"]) and d["dw"] and d["dh"]:
            part = part.resize((d["dw"], d["dh"]))
        r, g, b, a = d["rgba"]
        if (r, g, b, a) != (128, 128, 128, 128):
            px = part.split(); part = Image.merge("RGBA", [p.point(lambda v, m=m: min(255, v * m // 128)) for p, m in zip(px, (r, g, b, a))])
        lay_ = Image.new("RGBA", scr.size, (0, 0, 0, 0)); lay_.paste(part, (d["x"], d["y"])); scr.alpha_composite(lay_)
    return scr

if __name__ == "__main__":
    g = os.path.join(HERE, "..", "work", "unpacked", "GRP")
    lay = open(os.path.join(g, sys.argv[1]), "rb").read()
    sheets = [sgtx.decode(open(os.path.join(g, n), "rb").read()) if n != "-" else None for n in sys.argv[3:]]
    render(lay, sheets).save(sys.argv[2])
