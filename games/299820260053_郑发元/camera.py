"""相机类：跟随玩家，限制在地图边界内"""
from settings import MAP_WIDTH, MAP_HEIGHT


class Camera:
    def __init__(self, width, height):
        self.x = 0
        self.y = 0
        self.width = width
        self.height = height

    def follow(self, target, lerp=0.12):
        target_x = target.x - self.width // 2
        target_y = target.y - self.height // 2
        self.x += (target_x - self.x) * lerp
        self.y += (target_y - self.y) * lerp
        self.x = max(0, min(MAP_WIDTH - self.width, self.x))
        self.y = max(0, min(MAP_HEIGHT - self.height, self.y))

    def snap_to(self, target):
        """瞬间对准目标（用于初始化）"""
        self.x = max(0, min(MAP_WIDTH - self.width,
                            target.x - self.width // 2))
        self.y = max(0, min(MAP_HEIGHT - self.height,
                            target.y - self.height // 2))