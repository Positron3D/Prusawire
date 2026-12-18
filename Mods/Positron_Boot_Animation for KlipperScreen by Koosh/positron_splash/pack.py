"""pack.py FRAMEDIR OUT MS - packs PNG frames into one small run-length file"""
import sys, struct, numpy as np
from PIL import Image
d, out, ms = sys.argv[1], sys.argv[2], int(sys.argv[3])
n = int(open(d + '/count').read())
with open(out, 'wb') as f:
    for i in range(n):
        a = np.asarray(Image.open(f'{d}/frame-{i}.png').convert('RGB'))
        if i == 0: f.write(struct.pack('<5I', 0x49534f50, a.shape[1], a.shape[0], n, ms))
        p = a.reshape(-1, 3)
        s = np.concatenate([[0], np.flatnonzero((p[1:] != p[:-1]).any(1)) + 1])
        l = np.diff(np.append(s, len(p))); c = p[s]
        k = (l + 65534) // 65535                      # split very long runs
        c = np.repeat(c, k, 0); L = np.full(k.sum(), 65535); e = np.cumsum(k) - 1; L[e] = l - (k - 1) * 65535
        r = np.empty((len(L), 5), np.uint8); r[:, 0] = L & 255; r[:, 1] = L >> 8; r[:, 2:] = c
        f.write(struct.pack('<I', r.size)); f.write(r.tobytes())
print('packed', n, 'frames')
