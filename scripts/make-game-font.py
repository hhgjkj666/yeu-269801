"""裁一份共用的中文字体，给新写的 12 款网页游戏用。

原字体 SourceHanSansCN-Regular.ttf 有 11MB，pygbag 首屏要把它整包下下来，
太慢。这里只保留游戏界面真正会出现的字（约 600 个）+ 全 ASCII，
输出到 assets/font/game.ttf，体积一般 200~400KB。

用法：
    .\\.venv\\Scripts\\python.exe scripts\\make-game-font.py
"""

import sys
from pathlib import Path

from fontTools import subset

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "games_src" / "farm" / "font" / "SourceHanSansCN-Regular.ttf"
OUT = ROOT / "assets" / "font" / "game.ttf"

CHARS = (
    "的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经十三之进着等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计别她手角期根论运农指几九区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领七海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报斗完类八离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府称太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严龙飞"
    "开始游戏暂停继续重开重新开始得分最高分分数关卡剩余时间秒步数胜利失败再来一次点击鼠标按空格方向键左右上下选择难度简单普通困难连击完成下一关闭返回菜单操作说明恭喜通关加油别灰心记录新最佳当前方块下落消行旋转移动硬降落锁定预览下一个记牌翻面配对匹配错误正确数字合成合并滑动撤销悔棋雷区标记旗帜地雷爆炸安全首点提示推箱子目标墙通道推动角度力度瞄准发射泡泡颜色气泡消除地鼠锤子敲打命中落空台球杆袋口进球犯规音频节奏节拍判定完美良好失误漏掉迷宫出口钥匙迷雾视野探索发现打字单词输入速度血量生命保护攻击防御对手回合胜利者平局一杆清台接水管旋转管道连通漏水水源终点计时挑战模式等级经验金币购买皮肤商店音效开关背景音乐音量确认取消提示关于帮助说明作者班级姓名玩法教程新手指引开始吧准备好了吗结束本轮总分排行第一二三四五六七八九十零百千万亿"
    "·：，。！？、（）【】…—～"
)

# 补齐常用偏旁与数字字母标点
CHARS += "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
CHARS += " !@#$%^&*()-_=+[]{};:'\",.<>/?\\|`~"


def main() -> int:
    if not SRC.exists():
        print(f"字体源文件不存在：{SRC}")
        return 1
    text = "".join(dict.fromkeys(CHARS))  # 去重且保序
    OUT.parent.mkdir(parents=True, exist_ok=True)
    args = [
        str(SRC),
        f"--text={text}",
        f"--output-file={OUT}",
        "--no-subset-tables+=DSIG",
        "--layout-features=*",
        "--no-hinting",
        "--desubroutinize",
    ]
    subset.main(args)
    src_kb = SRC.stat().st_size / 1024
    out_kb = OUT.stat().st_size / 1024
    print(f"字符数 {len(text)}，{src_kb:.0f}KB → {out_kb:.0f}KB，输出 {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
