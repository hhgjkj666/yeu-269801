# 水管工

接水管：每格管道可 90° 旋转，BFS 判断从水源到出口是否连通，限时 90 秒。

## 操作

左键顺时针转，右键逆时针转；回车重开。

## 运行

```
pip install pygame-ce
python main.py
```

网页版由 Pygame + WebAssembly（pygbag）打包，主循环为 async。
