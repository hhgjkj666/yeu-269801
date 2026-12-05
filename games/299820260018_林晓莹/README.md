# 雷区排雷

扫雷：首点必安全（布雷避开首点及其八邻），空白格递归展开，三档难度。

## 操作

左键翻开，右键插旗，1/2/3 切难度，R 重开。

## 运行

```
pip install pygame-ce
python main.py
```

网页版由 Pygame + WebAssembly（pygbag）打包，主循环为 async。
