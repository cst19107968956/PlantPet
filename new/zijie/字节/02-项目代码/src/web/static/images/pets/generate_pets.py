#!/usr/bin/env python3
"""
生成植物侦探的萌版宠物占位图
使用 Pillow 绘制 cute 2D 风格植物角色
"""
from PIL import Image, ImageDraw, ImageFilter
import math
import os

OUTDIR = os.path.dirname(os.path.abspath(__file__))
SIZE = 512

def radial_gradient(size, center_color, edge_color):
    """创建径向渐变背景"""
    img = Image.new('RGB', size, edge_color)
    draw = ImageDraw.Draw(img)
    cx, cy = size[0] // 2, size[1] // 2
    max_r = int(math.sqrt(cx**2 + cy**2))
    for r in range(max_r, 0, -3):
        ratio = r / max_r
        r_col = int(center_color[0] * (1 - ratio) + edge_color[0] * ratio)
        g_col = int(center_color[1] * (1 - ratio) + edge_color[1] * ratio)
        b_col = int(center_color[2] * (1 - ratio) + edge_color[2] * ratio)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(r_col, g_col, b_col))
    return img

def add_shadow(draw, bbox, color=(0,0,0,40)):
    """添加柔和阴影"""
    pass  # 简化为纯形状

def draw_eyes(draw, cx, cy, eye_color=(30,30,30), happy=True, size=28):
    """绘制可爱眼睛"""
    # 左眼
    lx, ly = cx - 45, cy
    rx, ry = cx + 45, cy
    # 眼白
    draw.ellipse([lx-size, ly-size, lx+size, ly+size], fill=(255,255,255))
    draw.ellipse([rx-size, ry-size, rx+size, ry+size], fill=(255,255,255))
    # 瞳孔
    ps = size // 2 + 4
    draw.ellipse([lx-ps, ly-ps+2, lx+ps, ly+ps+2], fill=eye_color)
    draw.ellipse([rx-ps, ry-ps+2, rx+ps, ry+ps+2], fill=eye_color)
    # 高光
    hs = 6
    draw.ellipse([lx-ps+4, ly-ps, lx-ps+4+hs*2, ly-ps+hs*2], fill=(255,255,255))
    draw.ellipse([rx-ps+4, ry-ps, rx-ps+4+hs*2, ry-ps+hs*2], fill=(255,255,255))
    # 腮红
    blush = (255, 160, 170)
    draw.ellipse([lx-55, ly+25, lx-15, ly+55], fill=blush)
    draw.ellipse([rx+15, ry+25, rx+55, ry+55], fill=blush)

def draw_mouth(draw, cx, cy, mood='happy'):
    """绘制嘴巴"""
    if mood == 'happy':
        # 微笑弧线
        draw.arc([cx-30, cy-10, cx+30, cy+40], start=0, end=180, fill=(30,30,30), width=4)
    elif mood == 'sad':
        draw.arc([cx-30, cy+10, cx+30, cy+60], start=180, end=360, fill=(30,30,30), width=4)
    elif mood == 'surprised':
        draw.ellipse([cx-12, cy, cx+12, cy+24], fill=(30,30,30))
    elif mood == 'sleepy':
        draw.line([(cx-20, cy+15), (cx+20, cy+15)], fill=(30,30,30), width=4)
    else:
        draw.arc([cx-20, cy-5, cx+20, cy+25], start=0, end=180, fill=(30,30,30), width=3)

def draw_pet_base(bg_colors, body_func):
    """通用宠物绘制框架"""
    img = radial_gradient((SIZE, SIZE), bg_colors[0], bg_colors[1])
    draw = ImageDraw.Draw(img)
    body_func(draw, SIZE//2, SIZE//2 + 20)
    return img

# =======================
# 1. 绿萝宝宝 Greenie
# =======================
def draw_greenie(draw, cx, cy):
    # 身体 - 小 pot
    pot_w, pot_h = 100, 90
    draw.polygon([
        (cx - pot_w//2, cy + 40), (cx + pot_w//2, cy + 40),
        (cx + pot_w//2 + 10, cy + 40 + pot_h), (cx - pot_w//2 - 10, cy + 40 + pot_h)
    ], fill=(210, 140, 100))
    draw.rectangle([cx - pot_w//2 - 5, cy + 30, cx + pot_w//2 + 5, cy + 45], fill=(180, 110, 70))
    # 头部 - 大圆绿叶
    head_r = 90
    draw.ellipse([cx - head_r, cy - head_r - 40, cx + head_r, cy + head_r - 40], fill=(120, 200, 80))
    # 叶脉
    draw.arc([cx - head_r + 20, cy - head_r - 20, cx + head_r - 20, cy + head_r - 60], start=200, end=340, fill=(80, 160, 50), width=3)
    # 小叶
    for ox, oy, rot in [(-70, -60, -30), (70, -60, 30), (-50, -100, -45), (50, -100, 45)]:
        lr = 35
        draw.ellipse([cx + ox - lr, cy + oy - lr, cx + ox + lr, cy + oy + lr], fill=(100, 190, 65))
    draw_eyes(draw, cx, cy - 40, happy=True)
    draw_mouth(draw, cx, cy - 10, 'happy')

greenie = draw_pet_base(((200, 250, 180), (230, 255, 220)), draw_greenie)
greenie.save(os.path.join(OUTDIR, 'pet_greenie.png'))
print("Generated pet_greenie.png")

# =======================
# 2. 多肉球球 Succy
# =======================
def draw_succy(draw, cx, cy):
    # 身体是多层肉肉叶片
    layers = [
        (130, (255, 140, 160)),  # 底层大
        (100, (255, 170, 180)),
        (75, (255, 200, 200)),
        (50, (255, 230, 230)),   # 顶层小
    ]
    for r, col in layers:
        draw.ellipse([cx - r, cy - r + 20, cx + r, cy + r + 20], fill=col)
    # 顶部小芽
    draw.ellipse([cx - 15, cy - 55, cx + 15, cy - 25], fill=(150, 220, 120))
    draw_eyes(draw, cx, cy + 10, happy=True, size=24)
    draw_mouth(draw, cx, cy + 40, 'happy')

succy = draw_pet_base(((255, 220, 230), (255, 245, 250)), draw_succy)
succy.save(os.path.join(OUTDIR, 'pet_succy.png'))
print("Generated pet_succy.png")

# =======================
# 3. 仙人掌仔 Cacty
# =======================
def draw_cacty(draw, cx, cy):
    # 身体 - 椭圆
    bw, bh = 85, 130
    draw.ellipse([cx - bw, cy - bh, cx + bw, cy + bh], fill=(80, 180, 100))
    # 纹路
    for i in range(-2, 3):
        ox = i * 25
        draw.line([(cx + ox, cy - bh + 20), (cx + ox, cy + bh - 20)], fill=(60, 150, 80), width=3)
    # 左臂
    draw.ellipse([cx - bw - 35, cy - 20, cx - bw + 15, cy + 40], fill=(80, 180, 100))
    # 右臂
    draw.ellipse([cx + bw - 15, cy - 40, cx + bw + 35, cy + 20], fill=(80, 180, 100))
    # 红花
    flower_pts = []
    for i in range(5):
        angle = i * 72 - 90
        rad = math.radians(angle)
        fx = cx + int(18 * math.cos(rad))
        fy = cy - bh + int(18 * math.sin(rad))
        flower_pts.append((fx, fy))
    draw.polygon(flower_pts, fill=(255, 80, 80))
    draw.ellipse([cx - 8, cy - bh - 8, cx + 8, cy - bh + 8], fill=(255, 200, 50))
    # 刺（简化为小点）
    for sx, sy in [(cx-50, cy-60), (cx+50, cy-60), (cx-60, cy), (cx+60, cy), (cx-40, cy+60), (cx+40, cy+60)]:
        draw.ellipse([sx-2, sy-2, sx+2, sy+2], fill=(200, 240, 200))
    draw_eyes(draw, cx, cy - 10, happy=True, size=26)
    draw_mouth(draw, cx, cy + 20, 'happy')

cacty = draw_pet_base(((200, 240, 210), (235, 255, 240)), draw_cacty)
cacty.save(os.path.join(OUTDIR, 'pet_cacty.png'))
print("Generated pet_cacty.png")

# =======================
# 4. 向日葵妹 Sunny
# =======================
def draw_sunny(draw, cx, cy):
    # 花瓣
    petal_col = (255, 210, 60)
    for i in range(10):
        angle = i * 36
        rad = math.radians(angle)
        px = cx + int(90 * math.cos(rad))
        py = cy + int(90 * math.sin(rad))
        draw.ellipse([px - 25, py - 35, px + 25, py + 35], fill=petal_col)
    # 脸
    face_r = 65
    draw.ellipse([cx - face_r, cy - face_r, cx + face_r, cy + face_r], fill=(110, 70, 30))
    # 脸斑纹
    for i in range(6):
        angle = i * 60
        rad = math.radians(angle)
        sx = cx + int(35 * math.cos(rad))
        sy = cy + int(35 * math.sin(rad))
        draw.ellipse([sx-4, sy-4, sx+4, sy+4], fill=(80, 50, 20))
    draw_eyes(draw, cx, cy + 5, happy=True, size=26)
    draw_mouth(draw, cx, cy + 35, 'happy')
    # 茎
    draw.rectangle([cx - 12, cy + face_r, cx + 12, cy + face_r + 80], fill=(80, 160, 60))
    # 叶子
    draw.ellipse([cx - 40, cy + face_r + 50, cx + 10, cy + face_r + 80], fill=(90, 180, 70))
    draw.ellipse([cx - 10, cy + face_r + 40, cx + 40, cy + face_r + 70], fill=(90, 180, 70))

sunny = draw_pet_base(((255, 245, 200), (255, 252, 230)), draw_sunny)
sunny.save(os.path.join(OUTDIR, 'pet_sunny.png'))
print("Generated pet_sunny.png")

# =======================
# 5. 状态表情图标 (小图标 128x128)
# =======================
def make_status_icon(bg, fg, emoji_text=""):
    img = Image.new('RGB', (128, 128), bg)
    draw = ImageDraw.Draw(img)
    draw.ellipse([10, 10, 118, 118], fill=fg)
    if emoji_text:
        # 简化为形状
        pass
    return img

statuses = [
    ('status_happy', (200, 255, 200), (100, 200, 80)),
    ('status_thirsty', (200, 230, 255), (80, 160, 220)),
    ('status_sick', (255, 240, 200), (230, 180, 60)),
    ('status_sleep', (230, 210, 255), (160, 120, 200)),
    ('status_dying', (220, 220, 220), (150, 150, 150)),
]

for name, bg, fg in statuses:
    img = Image.new('RGB', (128, 128), bg)
    draw = ImageDraw.Draw(img)
    draw.ellipse([14, 14, 114, 114], fill=fg)
    img.save(os.path.join(OUTDIR, f'{name}.png'))
    print(f"Generated {name}.png")

print("\n所有宠物占位图生成完毕！")
