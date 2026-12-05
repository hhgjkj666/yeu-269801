"""极简 wave 写入器（仅网页版需要）

pygbag 的 WASM 运行时没有打包标准库的 `wave`，而星果大冒险用它把方波/三角波
写进内存再交给 pygame.mixer.Sound。这里按用到的接口补一份：只支持写入，
close() 时补上 RIFF/WAVE 头，产物与标准库一致。
"""

import struct


class _Writer:
    def __init__(self, fileobj):
        self.fileobj = fileobj
        self.channels = 1
        self.sampwidth = 2
        self.framerate = 22050
        self.frames = bytearray()
        self.closed = False

    def setnchannels(self, n):
        self.channels = int(n)

    def getsampwidth(self):
        return self.sampwidth

    def setsampwidth(self, w):
        self.sampwidth = int(w)

    def setframerate(self, r):
        self.framerate = int(r)

    def getframerate(self):
        return self.framerate

    def writeframesraw(self, data):
        self.frames += data

    def writeframes(self, data):
        self.frames += data

    def close(self):
        if self.closed:
            return
        data = bytes(self.frames)
        block_align = self.channels * self.sampwidth
        header = (
            b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
            + b"fmt " + struct.pack("<IHHIIHH", 16, 1, self.channels,
                                    self.framerate, self.framerate * block_align,
                                    block_align, self.sampwidth * 8)
            + b"data" + struct.pack("<I", len(data))
        )
        self.fileobj.write(header + data)
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def open(fileobj, mode="rb"):
    if "w" not in mode:
        raise NotImplementedError("这个精简版只支持写入（网页版只用到写入）")
    return _Writer(fileobj)


Error = OSError
