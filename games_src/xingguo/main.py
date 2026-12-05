import pygame
import random
import math
import os
import wave
import struct
import io
import json
import asyncio

pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)

WIDTH, HEIGHT = 900, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("星果大冒险 v5.0 - 第3关优化版")
clock = pygame.time.Clock()

# 字体
font_path = None
for p in ["C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc"]:
    if os.path.exists(p): font_path = p; break
font = pygame.font.Font(font_path, 20) if font_path else pygame.font.Font(None, 20)
font_mid = pygame.font.Font(font_path, 30) if font_path else pygame.font.Font(None, 30)
font_big = pygame.font.Font(font_path, 52) if font_path else pygame.font.Font(None, 52)
font_small = pygame.font.Font(font_path, 15) if font_path else pygame.font.Font(None, 15)

# 颜色
WHITE = (255,255,255); GOLD = (255,215,0); DARK = (40,40,60)
RED = (255,80,100); GREEN = (80,220,120); BLUE = (100,180,255)
PURPLE = (200,120,255); PINK = (255,150,180); CYAN = (100,255,220)
ORANGE = (255,160,50); BLACK = (0,0,0)

# ============ 存档系统 ============
SAVE_FILE = "save.txt"
def load_save():
    try:
        with open(SAVE_FILE, 'r') as f:
            data = json.load(f)
            return data.get("max_stage", 0), data.get("high_score", 0)
    except: return 0, 0
def save_progress(stage, score):
    data = {"max_stage": stage, "high_score": max(score, load_save()[1])}
    try:
        with open(SAVE_FILE, 'w') as f: json.dump(data, f)
    except: pass
max_stage, saved_high_score = load_save()

# ============ 音效 ============
_sound_cache = {}
def make_wav_sound(freq, duration=0.15, vol=0.3, wave_type="sine"):
    key = f"{freq}_{duration}_{vol}_{wave_type}"
    if key in _sound_cache: return _sound_cache[key]
    sr = 22050; frames = int(duration*sr)
    buf = io.BytesIO()
    with wave.open(buf,'wb') as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        for i in range(frames):
            t=i/sr; env=math.exp(-t*6)
            if wave_type=="sine": val=math.sin(2*math.pi*freq*t)
            elif wave_type=="square": val=1 if math.sin(2*math.pi*freq*t)>0 else -1
            elif wave_type=="triangle": val=2*abs(2*(freq*t-math.floor(freq*t+0.5)))-1
            else: val=math.sin(2*math.pi*freq*t)
            wf.writeframes(struct.pack('<h',int(val*env*vol*32767)))
    buf.seek(0)
    try:
        snd = pygame.mixer.Sound(buffer=buf.read())   # 网页版：不认 BytesIO，直接给字节
    except Exception:
        return None
    _sound_cache[key]=snd; return snd

snd_star=make_wav_sound(880,0.12,0.25)
snd_star_big=make_wav_sound(1320,0.18,0.3)
snd_hit=make_wav_sound(180,0.3,0.4,"square")
snd_shield=make_wav_sound(660,0.2,0.3)
snd_jump=make_wav_sound(520,0.1,0.2)
snd_dash=make_wav_sound(220,0.15,0.35,"triangle")
snd_combo=make_wav_sound(1040,0.08,0.2)
snd_heal=make_wav_sound(780,0.2,0.3)
snd_levelup=make_wav_sound(440,0.4,0.4,"triangle")
snd_clear=make_wav_sound(660,0.5,0.4,"triangle")
snd_gameover=make_wav_sound(200,0.6,0.4,"square")
snd_skill=make_wav_sound(1200,0.15,0.3,"triangle")

# ============ 粒子 ============
class Particle:
    def __init__(self,x,y,color,speed=3):
        self.x=x;self.y=y;angle=random.uniform(0,6.28);spd=random.uniform(1,speed)
        self.vx=math.cos(angle)*spd;self.vy=math.sin(angle)*spd
        self.life=0;self.max_life=random.randint(20,50);self.color=color;self.r=random.randint(2,6)
    def update(self):
        self.x+=self.vx;self.y+=self.vy;self.vy+=0.06;self.vx*=0.98;self.life+=1
        return self.life>self.max_life
    def draw(self,surf):
        a=max(0,255-int(255*self.life/self.max_life));r=max(1,int(self.r*(1-self.life/self.max_life)))
        s=pygame.Surface((r*2+2,r*2+2),pygame.SRCALPHA)
        pygame.draw.circle(s,(*self.color,a),(r+1,r+1),r)
        surf.blit(s,(int(self.x-r-1),int(self.y-r-1)))
particles=[]
def spawn_particles(x,y,color,count=8,speed=4):
    for _ in range(count): particles.append(Particle(x,y,color,speed))

class FloatingText:
    def __init__(self,x,y,text,color=WHITE,size=24):
        self.x=x;self.y=y;self.text=text;self.color=color;self.life=0;self.max_life=45;self.vy=-2
        f=pygame.font.Font(font_path,size) if font_path else pygame.font.Font(None,size)
        self.surf=f.render(text,True,color)
    def update(self):
        self.y+=self.vy;self.vy*=0.95;self.life+=1;return self.life>self.max_life
    def draw(self,surf):
        a=max(0,255-int(255*self.life/self.max_life));s=self.surf.copy();s.set_alpha(a)
        surf.blit(s,(int(self.x-s.get_width()//2),int(self.y)))
floating_texts=[]

# ============ 技能 ============
SKILLS = {
    "magnet":{"name":"磁吸","desc":"星星自动飞向玩家","type":"passive","icon":GOLD},
    "slowmo":{"name":"时间减速","desc":"敌人减速5秒 [1]","type":"active","icon":CYAN,"cooldown":600},
    "shield_plus":{"name":"护盾强化","desc":"护盾时间+50%","type":"passive","icon":BLUE},
    "pierce_dash":{"name":"穿透冲刺","desc":"冲刺撞碎敌人 [2]","type":"active","icon":ORANGE,"cooldown":450},
    "double_score":{"name":"双倍积分","desc":"星星分数×2","type":"passive","icon":PINK},
    "gravity":{"name":"引力场","desc":"吸住敌人5秒 [3]","type":"active","icon":PURPLE,"cooldown":500},
}
class SkillManager:
    def __init__(self):
        self.unlocked=set();self.cooldowns={};self.slowmo_timer=0;self.gravity_timer=0
    def unlock(self,skill_id):
        if skill_id not in self.unlocked:
            self.unlocked.add(skill_id)
            floating_texts.append(FloatingText(WIDTH//2,HEIGHT//2-80,f"解锁技能: {SKILLS[skill_id]['name']}!",GOLD,36))
            snd_levelup.play();return True
        return False
    def activate(self,skill_id):
        if skill_id not in self.unlocked or SKILLS[skill_id]["type"]!="active":return False
        if self.cooldowns.get(skill_id,0)>0:return False
        self.cooldowns[skill_id]=SKILLS[skill_id]["cooldown"]
        if skill_id=="slowmo":self.slowmo_timer=300
        elif skill_id=="gravity":self.gravity_timer=300
        snd_skill.play();floating_texts.append(FloatingText(WIDTH//2,80,f"{SKILLS[skill_id]['name']}!",CYAN,28))
        return True
    def update(self):
        for k in list(self.cooldowns):
            if self.cooldowns[k]>0:self.cooldowns[k]-=1
        if self.slowmo_timer>0:self.slowmo_timer-=1
        if self.gravity_timer>0:self.gravity_timer-=1
    def get_speed_mult(self):return 0.5 if self.slowmo_timer>0 else 1.0
    def is_gravity_active(self):return self.gravity_timer>0

# ============ Boss ============
class Boss:
    def __init__(self,boss_type):
        self.type=boss_type;self.x=WIDTH//2;self.y=80
        self.max_hp={0:300,1:500,2:800}[boss_type];self.hp=self.max_hp
        self.phase=1;self.timer=0;self.r=40;self.attack_timer=0
        self.bullets=[];self.color=[(255,80,80),(200,50,255),(255,200,50)][boss_type]
        self.name=["熔岩巨兽","暗影领主","星辰吞噬者"][boss_type]
    def update(self,tx,ty):
        self.timer+=1;self.attack_timer+=1
        self.x+=math.sin(self.timer*0.02)*2
        hp_ratio=self.hp/self.max_hp
        self.phase=3 if hp_ratio<0.3 else 2 if hp_ratio<0.6 else 1
        if self.type==0:
            interval=[40,25,15][self.phase-1]
            if self.attack_timer>interval:
                self.attack_timer=0
                a=math.atan2(ty-self.y,tx-self.x)+random.uniform(-0.3,0.3)
                self.bullets.append({"x":self.x,"y":self.y,"vx":math.cos(a)*4,"vy":math.sin(a)*4,"r":8,"color":ORANGE})
        elif self.type==1:
            if self.attack_timer>[50,35,20][self.phase-1]:
                self.attack_timer=0
                for i in range([4,6,8][self.phase-1]):
                    a=i*(6.28/[4,6,8][self.phase-1])+self.timer*0.05
                    self.bullets.append({"x":self.x,"y":self.y,"vx":math.cos(a)*3,"vy":math.sin(a)*3,"r":7,"color":PURPLE})
        elif self.type==2:
            if self.attack_timer>[30,20,10][self.phase-1]:
                self.attack_timer=0
                for i in range(2):
                    a=self.timer*0.1+i*math.pi
                    self.bullets.append({"x":self.x,"y":self.y,"vx":math.cos(a)*3.5,"vy":math.sin(a)*3.5,"r":6,"color":CYAN})
                if self.phase>=2:
                    a=math.atan2(ty-self.y,tx-self.x)
                    self.bullets.append({"x":self.x,"y":self.y,"vx":math.cos(a)*2.5,"vy":math.sin(a)*2.5,"r":9,"color":PINK,"homing":True})
        for b in self.bullets[:]:
            if b.get("homing"):
                dist=math.hypot(tx-b["x"],ty-b["y"])
                if dist>0:b["vx"]+=(tx-b["x"])/dist*0.15
            b["x"]+=b["vx"];b["y"]+=b["vy"]
            if b["x"]<-20 or b["x"]>WIDTH+20 or b["y"]<-20 or b["y"]>HEIGHT+20:
                self.bullets.remove(b)
    def draw(self,surf,time):
        pygame.draw.circle(surf,self.color,(int(self.x),int(self.y)),self.r)
        pygame.draw.circle(surf,(255,255,255,100),(int(self.x),int(self.y)),self.r+5,2)
        eo=math.sin(time*5)*5
        pygame.draw.circle(surf,WHITE,(int(self.x-12),int(self.y-5+eo)),10)
        pygame.draw.circle(surf,WHITE,(int(self.x+12),int(self.y-5+eo)),10)
        pygame.draw.circle(surf,RED,(int(self.x-12+math.sin(time*3)*3),int(self.y-3+eo)),6)
        pygame.draw.circle(surf,RED,(int(self.x+12+math.sin(time*3)*3),int(self.y-3+eo)),6)
        pygame.draw.polygon(surf,self.color,[(self.x-15,self.y-35),(self.x-5,self.y-50),(self.x-5,self.y-30)])
        pygame.draw.polygon(surf,self.color,[(self.x+15,self.y-35),(self.x+5,self.y-50),(self.x+5,self.y-30)])
        for b in self.bullets:
            pygame.draw.circle(surf,b["color"],(int(b["x"]),int(b["y"])),b["r"])
            pygame.draw.circle(surf,WHITE,(int(b["x"]),int(b["y"])),b["r"]//2)

# ============ 玩家（方向键冲刺版） ============
class Player:
    def __init__(self):
        self.x=WIDTH//2;self.y=HEIGHT//2;self.r=22
        self.lives=3;self.shield=0;self.invincible=0
        self.bounce=0;self.eye_blink=0;self.trail=[]
        self.dash_cooldown=0;self.dash_active=0;self.dash_pierce=False
        self.combo=0;self.combo_timer=0
        self.boss_collect_timer=0
        self._boss_hit_cd=0
        self._dash_dir_x=0
        self._dash_dir_y=0
    def update(self,mx,my,skills):
        if self.dash_active>0:
            self.x+=self._dash_dir_x;self.y+=self._dash_dir_y
            self.dash_active-=1
        else:
            if "magnet" in skills.unlocked:
                for c in collectibles:
                    if c.type=="star":
                        dx=c.x-self.x;dy=c.y-self.y;d=math.hypot(dx,dy)
                        if d<200 and d>0:c.x-=dx/d*3;c.y-=dy/d*3
            self.x+=(mx-self.x)*0.12;self.y+=(my-self.y)*0.12
        self.x=max(self.r,min(WIDTH-self.r,self.x));self.y=max(self.r,min(HEIGHT-self.r,self.y))
        for attr in ['shield','invincible','bounce','eye_blink','dash_cooldown']:
            if getattr(self,attr)>0:setattr(self,attr,getattr(self,attr)-1)
        if self.combo_timer>0:self.combo_timer-=1
        else:self.combo=0
        if self._boss_hit_cd>0:self._boss_hit_cd-=1
        self.trail.append((self.x,self.y))
        if len(self.trail)>15:self.trail.pop(0)
    def dash(self,dx,dy,skills):
        if self.dash_cooldown<=0 and (dx or dy):
            dist=math.hypot(dx,dy)
            if dist>0:
                self._dash_dir_x=dx/dist*18
                self._dash_dir_y=dy/dist*18
                self.dash_active=25
                self.dash_cooldown=120
                self.dash_pierce="pierce_dash" in skills.unlocked
                self.invincible=max(self.invincible,12)
                snd_dash.play();spawn_particles(self.x,self.y,CYAN,10,5)
                return True
        return False
    def draw(self,surf,time):
        for i,(tx,ty) in enumerate(self.trail):
            a=int(80*i/len(self.trail));r=int(self.r*0.5*i/len(self.trail))
            if r>0:
                s=pygame.Surface((r*2+2,r*2+2),pygame.SRCALPHA)
                pygame.draw.circle(s,(*(CYAN if self.dash_active>0 else (255,220,100)),a),(r+1,r+1),r)
                surf.blit(s,(int(tx-r-1),int(ty-r-1)))
        if self.shield>0:
            s=pygame.Surface((self.r*4,self.r*4),pygame.SRCALPHA)
            a=80+int(math.sin(time*8)*40)
            pygame.draw.circle(s,(100,200,255,a),(self.r*2,self.r*2),self.r*1.5,3)
            surf.blit(s,(int(self.x-self.r*2),int(self.y-self.r*2)))
        if self.invincible>0 and int(self.invincible/3)%2==0:return
        bo=math.sin(self.bounce*0.5)*4 if self.bounce>0 else 0
        col=CYAN if self.dash_active>0 else (255,220,80)
        pygame.draw.circle(surf,col,(int(self.x),int(self.y+bo)),self.r)
        pygame.draw.circle(surf,(255,240,150),(int(self.x-5),int(self.y-5+bo)),self.r//2)
        ey=self.y-5+bo
        pygame.draw.circle(surf,WHITE,(int(self.x-7),int(ey)),7)
        pygame.draw.circle(surf,WHITE,(int(self.x+7),int(ey)),7)
        if self.eye_blink>0:
            pygame.draw.line(surf,DARK,(self.x-12,ey),(self.x-2,ey),2)
            pygame.draw.line(surf,DARK,(self.x+2,ey),(self.x+12,ey),2)
        else:
            pygame.draw.circle(surf,DARK,(int(self.x-5+(self.x-mx)*0.02),int(ey)),4)
            pygame.draw.circle(surf,DARK,(int(self.x+9+(self.x-mx)*0.02),int(ey)),4)
        pygame.draw.circle(surf,(255,180,180),(int(self.x-12),int(self.y+5+bo)),5)
        pygame.draw.circle(surf,(255,180,180),(int(self.x+12),int(self.y+5+bo)),5)
        pygame.draw.arc(surf,DARK,(self.x-6,self.y+2+bo,12,10),0,math.pi,2)

# ============ 障碍物（SpikeBall/SpikeWall/Ghost 保持不变） ============
class SpikeBall:
    def __init__(self,speed_mult=1.0):
        self.r=random.randint(18,30);self.x=random.randint(self.r,WIDTH-self.r);self.y=-self.r-10
        self.speed=random.uniform(2,4)*speed_mult;self.spikes=random.randint(8,14);self.wobble=random.uniform(0,6.28)
        self.color=random.choice([RED,(255,120,80),PURPLE,(200,80,120)])
    def update(self):
        self.y+=self.speed;self.wobble+=0.1
        return self.y>HEIGHT+self.r+20
    def draw(self,surf):
        pygame.draw.circle(surf,self.color,(int(self.x),int(self.y)),self.r)
        for i in range(self.spikes):
            a=i*(6.28/self.spikes)+self.wobble*0.3
            sx=self.x+math.cos(a)*self.r;sy=self.y+math.sin(a)*self.r
            tx=self.x+math.cos(a)*(self.r+10);ty=self.y+math.sin(a)*(self.r+10)
            pygame.draw.line(surf,self.color,(sx,sy),(tx,ty),3)
        pygame.draw.circle(surf,WHITE,(int(self.x-6),int(self.y-4)),4)
        pygame.draw.circle(surf,WHITE,(int(self.x+6),int(self.y-4)),4)
class SpikeWall:
    def __init__(self):
        self.gap_width=max(80,random.randint(130,220)-10);self.gap_x=random.randint(60,WIDTH-60-self.gap_width)
        self.y=-80;self.speed=2.5;self.done=False
    def update(self):
        self.y+=self.speed
        if self.y>HEIGHT+20:self.done=True
        return self.done
    def draw(self,surf):
        if self.gap_x>0:
            pygame.draw.rect(surf,(80,60,100),(0,int(self.y),self.gap_x,60))
            for i in range(0,self.gap_x,20):pygame.draw.polygon(surf,(120,90,140),[(i,int(self.y)+60),(i+10,int(self.y)+60),(i+5,int(self.y)+30)])
        rs=self.gap_x+self.gap_width
        if rs<WIDTH:
            pygame.draw.rect(surf,(80,60,100),(rs,int(self.y),WIDTH-rs,60))
            for i in range(rs,WIDTH,20):pygame.draw.polygon(surf,(120,90,140),[(i,int(self.y)+60),(i+10,int(self.y)+60),(i+5,int(self.y)+30)])
    def check_collision(self,px,py,pr):
        if self.y+60<py-pr or self.y>py+pr:return False
        return px-pr<self.gap_x or px+pr>self.gap_x+self.gap_width
class Ghost:
    def __init__(self,speed_mult=1.0):
        self.x=random.choice([-30,WIDTH+30]);self.y=random.randint(100,HEIGHT-100)
        self.speed=random.uniform(1.5,2.5)*speed_mult;self.r=20;self.life=500
        self.color=random.choice([(150,100,255),(255,150,200),(100,200,255)])
    def update(self,tx,ty):
        d=math.hypot(tx-self.x,ty-self.y)
        if d>0:self.x+=(tx-self.x)/d*self.speed;self.y+=(ty-self.y)/d*self.speed
        self.life-=1;return self.life<=0
    def draw(self,surf,time):
        a=200+int(math.sin(time*4)*55)
        s=pygame.Surface((self.r*2+10,self.r*3),pygame.SRCALPHA)
        pygame.draw.ellipse(s,(*self.color,a),(5,5,self.r*2,self.r*2))
        for i in range(5):pygame.draw.circle(s,(*self.color,a),(5+i*(self.r*2//4),self.r+15),self.r//4)
        pygame.draw.circle(s,WHITE,(self.r-2,self.r),5);pygame.draw.circle(s,WHITE,(self.r+7,self.r),5)
        pygame.draw.circle(s,DARK,(self.r-1,self.r+1),3);pygame.draw.circle(s,DARK,(self.r+8,self.r+1),3)
        surf.blit(s,(int(self.x-self.r-5),int(self.y-self.r-5)))

# ============ 收集品 ============
class Collectible:
    def __init__(self,x,y,ctype,is_big=False):
        self.x=x;self.y=y;self.type=ctype;self.is_big=is_big
        self.r=16 if is_big else 10;self.speed=random.uniform(2,3.5);self.wobble=random.uniform(0,6.28)
    def update(self):
        self.y+=self.speed;self.wobble+=0.08
        return self.y>HEIGHT+30
    def draw(self,surf):
        if self.type=="star":
            col=GOLD if self.is_big else (255,240,100)
            pts=[(self.x+math.cos(i*math.pi/5-math.pi/2+self.wobble*0.02)*(self.r if i%2==0 else self.r*0.45),
                  self.y+math.sin(i*math.pi/5-math.pi/2+self.wobble*0.02)*(self.r if i%2==0 else self.r*0.45)) for i in range(10)]
            pygame.draw.polygon(surf,col,pts)
        elif self.type=="shield":
            s=pygame.Surface((self.r*2+4,self.r*2+4),pygame.SRCALPHA)
            pygame.draw.circle(s,(100,200,255,180),(self.r+2,self.r+2),self.r,2)
            surf.blit(s,(int(self.x-self.r-2),int(self.y-self.r-2)))
        elif self.type=="heart":
            s=pygame.Surface((self.r*2+4,self.r*2+4),pygame.SRCALPHA)
            pygame.draw.circle(s,RED,(self.r-2,self.r-2),6);pygame.draw.circle(s,RED,(self.r+6,self.r-2),6)
            pygame.draw.polygon(s,RED,[(self.r-8,self.r),(self.r+10,self.r),(self.r+1,self.r+12)])
            surf.blit(s,(int(self.x-self.r-2),int(self.y-self.r-2)))
    def check_collision(self,px,py,pr):
        return math.hypot(self.x-px,self.y-py)<self.r+pr*0.6

# ============ 关卡 ============
STAGES = [
    ("normal","青草平原",(135,206,120),(255,250,200),1800,50,False,False),
    ("normal","尖刺峡谷",(100,180,220),(200,150,180),2100,120,True,False),
    ("boss","熔岩巨兽",(150,50,30),(80,20,10),9999,1,False,False),
    ("normal","幽灵森林",(60,40,100),(30,10,50),2400,220,True,True),
    ("normal","星空深渊",(10,10,40),(40,20,60),2700,350,True,True),
    ("boss","暗影领主",(50,0,80),(20,0,40),9999,1,False,False),
    ("normal","终极试炼",(80,0,0),(20,0,40),3000,500,True,True),
    ("boss","星辰吞噬者",(0,0,30),(20,10,50),9999,1,False,False),
]
SKILL_UNLOCKS = [0,1,3,4,6]

# ============ 游戏状态 ============
game_state = "start"
current_stage = 0
score = 0; high_score = max(saved_high_score, 0)
stage_timer = 0; stage_cleared = False
player = Player()
skills = SkillManager()
obstacles = []; collectibles = []
spawn_timer=collect_timer=wall_timer=ghost_timer=0
flash_red=0; shake=0; transition_timer=0; boss=None

def start_stage(idx, reset_score=False):
    global current_stage,stage_timer,player,obstacles,collectibles
    global spawn_timer,wall_timer,ghost_timer,collect_timer,boss,stage_cleared,transition_timer,score
    current_stage=idx;stage_timer=0;stage_cleared=False
    player=Player();obstacles=[];collectibles=[]
    spawn_timer=wall_timer=ghost_timer=collect_timer=0
    boss=None;transition_timer=0
    if reset_score: score=0
    if idx in SKILL_UNLOCKS:
        skill_keys=list(SKILLS.keys())
        unlock_idx=SKILL_UNLOCKS.index(idx)
        if unlock_idx<len(skill_keys):skills.unlock(skill_keys[unlock_idx])

# ============ 主循环 ============
running = True

async def _pygbag_loop():
    global BLACK, BLUE, Boss, CYAN, DARK, GOLD, GREEN, HEIGHT, ORANGE, PINK, PURPLE, RED, SAVE_FILE, SKILLS, SKILL_UNLOCKS, STAGES, WHITE, WIDTH, _boss_hit_cd, _dash_dir_x, _dash_dir_y, _sound_cache, a, angle, attack_timer, bo, boss, boss_collect_timer, bounce, buf, buffer, bullets, channels, clock, col, collect_timer, collectibles, color, combo, combo_timer, cooldowns, count, current_stage, d, dash_active, dash_cooldown, dash_pierce, data, dist, done, duration, dx, dy, env, eo, ey, eye_blink, f, flash_red, floating_texts, font, font_big, font_mid, font_path, font_small, frames, frequency, game_state, gap_width, gap_x, ghost_timer, gravity_timer, high_score, hp, hp_ratio, interval, invincible, is_big, key, life, lives, max_hp, max_life, max_stage, name, obstacles, particles, phase, player, pts, r, reset_score, rs, running, s, saved_high_score, score, screen, shake, shield, size, skill_id, skill_keys, skills, slowmo_timer, snd, snd_clear, snd_combo, snd_dash, snd_gameover, snd_heal, snd_hit, snd_jump, snd_levelup, snd_shield, snd_skill, snd_star, snd_star_big, spawn_timer, spd, speed, speed_mult, spikes, sr, stage_cleared, stage_timer, surf, sx, sy, t, text, timer, trail, transition_timer, tx, ty, type, unlock_idx, unlocked, val, vol, vx, vy, wall_timer, wave_type, wobble, x, y

    global ORANGE, PURPLE, RED, SAVE_FILE, SKILLS, SKILL_UNLOCKS, STAGES, WHITE, WIDTH, _sound_cache, clock, current_stage, flash_red, floating_texts, font, font_big, font_mid, font_path, font_small, game_state, max_stage, obstacles, particles, player, running, score, screen, skills, snd_clear, snd_combo, snd_dash, snd_gameover, snd_heal, snd_hit, snd_jump, snd_levelup, snd_shield, snd_skill, snd_star, snd_star_big, spawn_timer, stage_timer
    global _, b, c, game_state, k, p, score, spawn_timer, running
    while running:
        mx,my=pygame.mouse.get_pos();time=pygame.time.get_ticks()*0.001
        keys=pygame.key.get_pressed()  # ← 每帧获取键盘状态（给方向键冲刺用）

        for event in pygame.event.get():
            if event.type==pygame.QUIT:running=False
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_ESCAPE:running=False
                if event.key==pygame.K_SPACE:
                    if game_state=="start":
                        start_stage(max_stage, reset_score=True);game_state="playing";snd_jump.play()
                    elif game_state=="level_transition":game_state="playing";snd_jump.play()
                    elif game_state=="game_over":
                        start_stage(current_stage, reset_score=False);game_state="playing";snd_jump.play()
                    elif game_state=="victory":game_state="start"
                if event.key==pygame.K_r and game_state=="game_over":
                    start_stage(0, reset_score=True);game_state="playing";snd_jump.play()
                if event.key==pygame.K_1 and game_state=="playing":skills.activate("slowmo")
                if event.key==pygame.K_2 and game_state=="playing":skills.activate("pierce_dash")
                if event.key==pygame.K_3 and game_state=="playing":skills.activate("gravity")
                # Shift冲刺（方向键控制）
                if event.key==pygame.K_LSHIFT and game_state=="playing":
                    k=pygame.key.get_pressed()  # 重新获取，确保检测到
                    dx=(k[pygame.K_RIGHT]-k[pygame.K_LEFT])*10
                    dy=(k[pygame.K_DOWN]-k[pygame.K_UP])*10
                    player.dash(dx,dy,skills)
            if event.type==pygame.MOUSEBUTTONDOWN:
                if event.button==1:
                    if game_state=="start":
                        start_stage(max_stage, reset_score=True);game_state="playing";snd_jump.play()
                    elif game_state=="level_transition":game_state="playing";snd_jump.play()
                    elif game_state=="game_over":
                        if HEIGHT//2+90 < my < HEIGHT//2+130:
                            start_stage(current_stage, reset_score=False);game_state="playing";snd_jump.play()
                        elif HEIGHT//2+135 < my < HEIGHT//2+175:
                            start_stage(0, reset_score=True);game_state="playing";snd_jump.play()
                    elif game_state=="victory":game_state="start"
                    elif game_state=="playing":
                        # 左键冲刺：Boss关自动朝Boss，普通关朝鼠标
                        st_now=STAGES[current_stage]
                        if st_now[0]=="boss" and boss:
                            player.dash(boss.x-player.x, boss.y-player.y, skills)
                        else:
                            player.dash(mx-player.x, my-player.y, skills)

        # 背景
        st=STAGES[min(current_stage,len(STAGES)-1)]
        bt,bb=st[2],st[3]
        for y in range(HEIGHT):
            t=y/HEIGHT
            pygame.draw.line(screen,(int(bt[0]*(1-t)+bb[0]*t),int(bt[1]*(1-t)+bb[1]*t),int(bt[2]*(1-t)+bb[2]*t)),(0,y),(WIDTH,y))
        random.seed(42)
        for _ in range(25):
            sx=random.randint(0,WIDTH);sy=random.randint(0,HEIGHT//2)
            sa=100+int(math.sin(time*2+sx*0.01)*55)
            s=pygame.Surface((3,3),pygame.SRCALPHA)
            pygame.draw.circle(s,(255,255,255,sa),(1,1),1);screen.blit(s,(sx,sy))
        random.seed()

        if game_state=="playing":
            st=STAGES[current_stage];stage_timer+=1
            if random.random()<0.005:player.eye_blink=8
            skills.update();player.update(mx,my,skills)
            speed_mult=skills.get_speed_mult()

            if st[0]=="boss":
                boss_idx=sum(1 for i in range(current_stage) if STAGES[i][0]=="boss")
                if boss is None:boss=Boss(boss_idx)
                boss.update(player.x,player.y)
                for b in boss.bullets[:]:
                    if math.hypot(b["x"]-player.x,b["y"]-player.y)<b["r"]+player.r-4:
                        if player.dash_active>0:
                            boss.bullets.remove(b);spawn_particles(b["x"],b["y"],CYAN,5)
                        elif player.shield>0:player.shield=0;boss.bullets.remove(b);spawn_particles(b["x"],b["y"],BLUE,8)
                        elif player.invincible<=0:
                            player.lives-=1;player.invincible=60;player.bounce=15;flash_red=8;shake=10
                            spawn_particles(player.x,player.y,RED,20,6);snd_hit.play()
                            if player.lives<=0:
                                game_state="game_over"
                                if score>high_score:high_score=score;save_progress(current_stage,score)
                        else:boss.bullets.remove(b)
                # ===== 玩家撞Boss（修复版）=====
                hit_range=boss.r+player.r+15
                dist=math.hypot(boss.x-player.x,boss.y-player.y)
                if boss and dist<hit_range:
                    if player.dash_active>0 and player._boss_hit_cd<=0:
                        boss.hp-=8
                        player._boss_hit_cd=15
                        player.invincible=max(player.invincible, 15)
                        shake=8
                        spawn_particles(boss.x,boss.y,ORANGE,20)
                        floating_texts.append(FloatingText(boss.x,boss.y-30,"-8",ORANGE,28))
                        snd_hit.play()
                    elif player.invincible<=0 and not player.dash_active>0:
                        player.lives-=1;player.invincible=60;flash_red=8;shake=10;snd_hit.play()
                player.boss_collect_timer+=1
                if player.boss_collect_timer>80:
                    player.boss_collect_timer=0
                    cx=random.randint(40,WIDTH-40)
                    collectibles.append(Collectible(cx,-20,"star",random.random()<0.2))
                if boss.hp<=0:
                    stage_cleared=True;game_state="level_transition";snd_clear.play()
                    spawn_particles(boss.x,boss.y,GOLD,50,10)
                    score+=500;floating_texts.append(FloatingText(WIDTH//2,HEIGHT//2,"+500 击败Boss!",GOLD,40))
                    new_max=max(max_stage,current_stage+1)
                    save_progress(new_max,score)
            else:
                spawn_timer+=1
                if spawn_timer>random.randint(30,60):
                    obstacles.append(SpikeBall(speed_mult));spawn_timer=0
                if st[6]:
                    wall_timer+=1
                    if wall_timer>120:obstacles.append(SpikeWall());wall_timer=0
                if st[7]:
                    ghost_timer+=1
                    if ghost_timer>200:obstacles.append(Ghost(speed_mult));ghost_timer=0
                collect_timer+=1
                if collect_timer>35:
                    collect_timer=0
                    cx=random.randint(40,WIDTH-40)
                    rnd=random.random()
                    ctype="heart" if rnd<0.08 else "shield" if rnd<0.25 else "star"
                    collectibles.append(Collectible(cx,-20,ctype,random.random()<0.15))

            for obs in obstacles[:]:
                if isinstance(obs,SpikeBall):
                    done=obs.update()
                    if done:obstacles.remove(obs);continue
                    if math.hypot(obs.x-player.x,obs.y-player.y)<obs.r+player.r-4:
                        if player.dash_active>0 and player.dash_pierce:
                            obstacles.remove(obs);spawn_particles(obs.x,obs.y,ORANGE,10);snd_hit.play()
                        elif player.shield>0:player.shield=0;obstacles.remove(obs);spawn_particles(obs.x,obs.y,BLUE,15);snd_shield.play()
                        elif player.invincible<=0:
                            player.lives-=1;player.invincible=60;player.bounce=15;flash_red=8;shake=10
                            spawn_particles(player.x,player.y,RED,20,6);snd_hit.play()
                            if player.lives<=0:
                                game_state="game_over"
                                if score>high_score:high_score=score
                                save_progress(max(max_stage,current_stage),score)
                elif isinstance(obs,SpikeWall):
                    done=obs.update()
                    if done:obstacles.remove(obs);continue
                    if obs.check_collision(player.x,player.y,player.r):
                        if player.shield>0:player.shield=0;obs.done=True;spawn_particles(player.x,player.y,BLUE,10)
                        elif player.invincible<=0:
                            player.lives-=1;player.invincible=60;flash_red=8;shake=10;snd_hit.play()
                            if player.lives<=0:
                                game_state="game_over"
                                if score>high_score:high_score=score
                                save_progress(max(max_stage,current_stage),score)

            mult=2 if "double_score" in skills.unlocked else 1
            for col in collectibles[:]:
                col.update()
                if col.y>HEIGHT+30:collectibles.remove(col);continue
                if col.check_collision(player.x,player.y,player.r):
                    if col.type=="star":
                        player.combo+=1;player.combo_timer=120
                        add=(50 if col.is_big else 10)*mult
                        score+=add;spawn_particles(col.x,col.y,GOLD,8,5)
                        floating_texts.append(FloatingText(col.x,col.y-20,f"+{add}",GOLD))
                        if col.is_big:snd_star_big.play()
                        else:snd_star.play()
                    elif col.type=="shield":
                        dur=360 if "shield_plus" in skills.unlocked else 240
                        player.shield=dur;spawn_particles(col.x,col.y,BLUE,10,4);snd_shield.play()
                    elif col.type=="heart":
                        if player.lives<5:player.lives+=1
                        spawn_particles(col.x,col.y,RED,10,4);snd_heal.play()
                    collectibles.remove(col)

            for p in particles[:]:
                if p.update():particles.remove(p)
            for ft in floating_texts[:]:
                if ft.update():floating_texts.remove(ft)

            if st[0]=="normal" and stage_timer>=st[4] and score>=st[5] and not stage_cleared:
                stage_cleared=True;game_state="level_transition";snd_clear.play()
                save_progress(max(max_stage,current_stage+1),score)

        elif game_state=="level_transition":
            transition_timer+=1
            for p in particles[:]:
                if p.update():particles.remove(p)
            if transition_timer>120:
                if current_stage+1<len(STAGES):
                    start_stage(current_stage+1);game_state="playing"
                else:
                    game_state="victory"
                    if score>high_score:high_score=score
                    save_progress(len(STAGES)-1,score)

        shake_x=random.randint(-shake,shake) if shake>0 else 0
        shake_y=random.randint(-shake,shake) if shake>0 else 0
        if shake>0:shake-=1

        for obs in obstacles:
            if isinstance(obs,SpikeBall):obs.draw(screen)
            elif isinstance(obs,SpikeWall):obs.draw(screen)
            elif isinstance(obs,Ghost):obs.draw(screen,time)
        for col in collectibles:col.draw(screen)
        if boss and game_state=="playing":boss.draw(screen,time)
        if game_state in ["playing","level_transition","game_over","victory"]:player.draw(screen,time)
        for p in particles:p.draw(screen)
        for ft in floating_texts:ft.draw(screen)

        if flash_red>0:
            s=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)
            s.fill((255,0,0,flash_red*20));screen.blit(s,(0,0));flash_red-=1

        if game_state=="playing":
            st=STAGES[current_stage]
            screen.blit(font_mid.render(f"{st[1]}",True,WHITE),(WIDTH//2-40,8))
            screen.blit(font.render(f"❤×{player.lives} 分数:{score}",True,WHITE),(15,10))
            if st[0]=="normal":
                prog=min(1.0,stage_timer/st[4])
                pygame.draw.rect(screen,(60,60,80),(WIDTH//2-100,45,200,8))
                pygame.draw.rect(screen,GREEN,(WIDTH//2-100,45,int(200*prog),8))
            if boss:
                bar_w=400
                pygame.draw.rect(screen,(60,0,0),(WIDTH//2-bar_w//2,45,bar_w,15))
                pygame.draw.rect(screen,RED,(WIDTH//2-bar_w//2,45,int(bar_w*boss.hp/max(1,boss.max_hp)),15))
                screen.blit(font_small.render(f"{boss.name} 阶段{boss.phase}",True,WHITE),(WIDTH//2-bar_w//2,62))
            sy=HEIGHT-80
            for i,skid in enumerate(["slowmo","pierce_dash","gravity"]):
                if skid in skills.unlocked:
                    cd=skills.cooldowns.get(skid,0)
                    pygame.draw.rect(screen,(40,40,60),(15+i*80,sy,70,25))
                    c=SKILLS[skid]["icon"] if cd<=0 else (100,100,100)
                    pygame.draw.rect(screen,c,(15+i*80,sy,70,25),2)
                    screen.blit(font_small.render(f"{i+1}:{SKILLS[skid]['name']}",True,c),(18+i*80,sy+4))
                    if cd>0:screen.blit(font_small.render(f"{cd//60}s",True,WHITE),(55+i*80,sy+4))
            py=HEIGHT-45
            passive_text=" | ".join([SKILLS[k]["name"] for k in skills.unlocked if SKILLS[k]["type"]=="passive"])
            if passive_text:screen.blit(font_small.render(f"被动: {passive_text}",True,(180,255,180)),(15,py))

        elif game_state=="start":
            s=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA);s.fill((0,0,0,120));screen.blit(s,(0,0))
            t=font_big.render("星果大冒险 v5.0",True,GOLD)
            screen.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-160))
            if max_stage > 0:
                st_name=STAGES[min(max_stage,len(STAGES)-1)][1]
                screen.blit(font_mid.render(f"存档: 已通关至「{st_name}」",True,CYAN),(WIDTH//2-130,HEIGHT//2-90))
                screen.blit(font_mid.render(f"空格/点击 → 从第{max_stage+1}关继续",True,GREEN),(WIDTH//2-160,HEIGHT//2-50))
                screen.blit(font.render("按R → 从头开始",True,ORANGE),(WIDTH//2-60,HEIGHT//2-15))
            else:
                screen.blit(font_mid.render("空格/点击 开始游戏",True,GREEN),(WIDTH//2-100,HEIGHT//2-50))
            screen.blit(font.render("鼠标移动 | ↑↓←→冲刺 | 左键/Shift冲刺 | 1/2/3技能",True,WHITE),(WIDTH//2-180,HEIGHT//2+30))
            screen.blit(font.render(f"最高分: {high_score}",True,GOLD),(WIDTH//2-50,HEIGHT//2+70))

        elif game_state=="level_transition":
            s=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA);s.fill((0,0,0,80));screen.blit(s,(0,0))
            if transition_timer<60:
                t=font_big.render(f"{STAGES[current_stage][1]} 完成!",True,GOLD)
                screen.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-30))
            else:
                if current_stage+1<len(STAGES):
                    nxt=STAGES[current_stage+1]
                    t=font_big.render(f"下一关: {nxt[1]}",True,CYAN)
                    screen.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-40))
                    screen.blit(font.render("空格继续",True,GREEN),(WIDTH//2-40,HEIGHT//2+20))

        elif game_state=="game_over":
            s=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA);s.fill((0,0,0,170));screen.blit(s,(0,0))
            t=font_big.render("游戏结束",True,RED)
            screen.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-120))
            screen.blit(font_mid.render(f"止步于: {STAGES[current_stage][1]}",True,WHITE),(WIDTH//2-100,HEIGHT//2-50))
            screen.blit(font_mid.render(f"分数: {score}",True,WHITE),(WIDTH//2-50,HEIGHT//2-10))
            screen.blit(font_mid.render(f"最高: {max(high_score,score)}",True,GOLD),(WIDTH//2-60,HEIGHT//2+30))
            pygame.draw.rect(screen,(60,120,60),(WIDTH//2-120,HEIGHT//2+85,240,40))
            screen.blit(font_mid.render("重试本关",True,WHITE),(WIDTH//2-35,HEIGHT//2+90))
            pygame.draw.rect(screen,(120,60,60),(WIDTH//2-120,HEIGHT//2+135,240,40))
            screen.blit(font_mid.render("从头开始",True,WHITE),(WIDTH//2-45,HEIGHT//2+140))

        elif game_state=="victory":
            s=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA);s.fill((0,0,0,170));screen.blit(s,(0,0))
            t=font_big.render("🎉 全部通关！",True,GOLD)
            screen.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-80))
            screen.blit(font_mid.render(f"最终分数: {score}",True,WHITE),(WIDTH//2-70,HEIGHT//2))
            screen.blit(font_mid.render("空格 返回菜单",True,GREEN),(WIDTH//2-80,HEIGHT//2+50))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(_pygbag_loop())
