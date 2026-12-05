import os
from PIL import Image

# ========== 这里改好了！！ ==========
SRC = r"./raw_img"
DST = r"./assets"
# ==================================

FILES = [
    "peashooter.png", "sunflower.png", "wallnut.png",
    "zombie_bucket.png", "zombie_cone.png", "zombie_normal.png",
]

def remove_white(im: Image.Image, tol: int = 240) -> Image.Image:
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if r >= tol and g >= tol and b >= tol:
                px[x, y] = (r, g, b, 0)
            elif r >= 200 and g >= 200 and b >= 200:
                white = min(r, g, b)
                alpha = int(255 * (255 - white) / 55)
                px[x, y] = (r, g, b, max(0, min(255, alpha)))
    return im

os.makedirs(DST, exist_ok=True)
for name in FILES:
    src_path = os.path.join(SRC, name)
    dst_path = os.path.join(DST, name)
    if not os.path.exists(src_path):
        print(f"警告：找不到文件 {src_path}，跳过")
        continue
    im = Image.open(src_path)
    im = remove_white(im)
    im.save(dst_path)
    print("saved:", dst_path, im.size)
