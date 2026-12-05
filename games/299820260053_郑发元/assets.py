"""资源加载模块：字体、图片、音效"""
import os
import pygame
from settings import PLAYER_IMAGE_NAMES, KOBE_IMAGE_NAMES


# ---------- 字体 ----------
def _load_fonts():
    """初始化字体（必须在 pygame.init() 之后调用）"""
    try:
        return {
            "large": pygame.font.SysFont("simhei", 48),
            "medium": pygame.font.SysFont("simhei", 32),
            "small": pygame.font.SysFont("simhei", 24),
            "tiny": pygame.font.SysFont("simhei", 18),
        }
    except Exception:
        return {
            "large": pygame.font.Font(None, 48),
            "medium": pygame.font.Font(None, 32),
            "small": pygame.font.Font(None, 24),
            "tiny": pygame.font.Font(None, 18),
        }


FONTS = {}


def init_assets():
    """在 pygame.init() 之后调用，初始化字体和混音器"""
    global FONTS
    FONTS = _load_fonts()


def get_font(name):
    return FONTS.get(name)


# ---------- 图片 ----------
def load_image(names):
    for name in names:
        if os.path.exists(name):
            try:
                return pygame.image.load(name).convert_alpha()
            except Exception as e:
                print(f"加载 {name} 失败: {e}")
    return None


def load_player_image():
    return load_image(PLAYER_IMAGE_NAMES)


def load_kobe_icon(target_size=32):
    img = load_image(KOBE_IMAGE_NAMES)
    if img is None:
        return None
    orig_w, orig_h = img.get_size()
    scale = target_size / max(orig_w, orig_h)
    new_w = int(orig_w * scale)
    new_h = int(orig_h * scale)
    return pygame.transform.smoothscale(img, (new_w, new_h))


# ---------- 音效 ----------
def load_sound(filename, volume=0.6):
    """
    加载音效文件。
    如果 pygame.mixer 未初始化或文件不存在，返回 None。
    """
    if not os.path.exists(filename):
        print(f"未找到音效文件: {filename}")
        return None
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        sound = pygame.mixer.Sound(filename)
        sound.set_volume(volume)
        return sound
    except Exception as e:
        print(f"加载音效 {filename} 失败: {e}")
        return None


def load_hurt_sound():
    """加载受伤音效 laoda.mp3"""
    return load_sound("man.mp3", volume=0.7)