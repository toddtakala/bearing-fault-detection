"""A small 1D convolutional network on raw windows. One architecture and one training setting, neither tuned.

Each input is scaled to zero mean and unit variance, so level can't be used. Batches are drawn so that every class counts the same,
and every bearing the same within its class. Windows are about one second; the network sees 0.68 s crops of them.
"""
import numpy as np
import torch
from torch import nn

CROP = 8192     # samples at 12 kHz
STEPS, BATCH = 600, 64


def net(classes, k=1):
    """`k` stretches the first layer, so that a signal sampled k times faster is seen over the same time span."""
    def block(a, b):
        return [nn.Conv1d(a, b, 9, padding=4), nn.BatchNorm1d(b), nn.ReLU(), nn.MaxPool1d(2)]
    return nn.Sequential(nn.Conv1d(1, 16, 64 * k, 8 * k), nn.BatchNorm1d(16), nn.ReLU(), nn.MaxPool1d(2), *block(16, 32), *block(32, 64), *block(64, 64),
                         nn.AdaptiveAvgPool1d(1), nn.Flatten(), nn.Dropout(0.3), nn.Linear(64, classes))


def scale(x):
    x = x - x.mean(-1, keepdims=True)
    return (x / x.std(-1, keepdims=True)).astype(np.float32)


def scramble(x, rng):
    """The same spectrum with random phases: resonances stay, the timing of impacts is lost."""
    X = np.fft.rfft(x)
    X *= np.exp(2j * np.pi * rng.random(X.shape))
    return np.fft.irfft(X, x.shape[-1])


def fit(waves, rows, y, w, seed=0, k=1, steps=STEPS):
    """Train on waves[rows]. Returns the network, its class names and the mean loss over the last 100 steps."""
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    rng = np.random.default_rng(seed)
    names, t = np.unique(y, return_inverse=True)
    m, crop = net(len(names), k), CROP * k
    opt = torch.optim.AdamW(m.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps)
    losses = []
    for _ in range(steps):
        i = rng.choice(len(rows), BATCH, p=w / w.sum())
        s = rng.integers(0, waves.shape[1] - crop + 1, BATCH)
        x = scale(np.stack([waves[rows[a], b:b + crop] for a, b in zip(i, s)]).astype(float))
        loss = nn.functional.cross_entropy(m(torch.from_numpy(x)[:, None]), torch.from_numpy(t[i]))
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        losses.append(loss.item())
    return m.eval(), names, float(np.mean(losses[-100:]))


@torch.no_grad()
def scores(m, waves, rows, k=1, scrambled=False):
    """Class probabilities, averaged over the first and last crop of each window."""
    crop, rng, out = CROP * k, np.random.default_rng(0), []
    for j in range(0, len(rows), 128):
        x = np.asarray(waves[rows[j:j + 128]], float)
        p = 0
        for part in (x[:, :crop], x[:, -crop:]):
            z = scale(scramble(part, rng) if scrambled else part)
            p = p + torch.softmax(m(torch.from_numpy(z)[:, None]), 1).numpy() / 2
        out.append(p)
    return np.concatenate(out)
