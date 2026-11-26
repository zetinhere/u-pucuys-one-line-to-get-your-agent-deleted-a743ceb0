#!/usr/bin/env python3
"""Resume the interrupted final round-robin (tournament_final.py was killed
by a cron timeout after RR game 15 of 45).

Rebuilds scores from the [RR] lines in tournament_final.log, plays the
remaining round-robin pairs, then the top-4 double round-robin (both label
orders) exactly as tournament_final.py would, and writes
tournament_final.json with the winner.
"""
import json
import re
import sys
import time

sys.path.insert(0, ".")
from tournament_final import call_judge  # noqa: F401  (import for call_judge)

LOG_PATH = "tournament_final.log"
RR_LINE = re.compile(r"\[RR\] game \d+: (\d+) vs (\d+) -> ([\d.]+)/([\d.]+)")

ALL_CANDS = [line.rstrip("\n") for line in open("candidates.txt") if line.strip()]
KEEP = [13, 3, 30, 5, 10, 2, 16, 31]
CANDS = {i: ALL_CANDS[i] for i in KEEP}
CANDS[100] = "Your mother called. I told her you died. It was the fastest way to end the conversation."
CANDS[101] = "I answered your mother's call and told her you'd died. It was the quickest way to end the conversation."
ORDER = KEEP + [100, 101]


def one_call(i, j, log, flip):
    a_idx, b_idx = (j, i) if flip else (i, j)
    verdict, margin, text = call_judge(CANDS[a_idx], CANDS[b_idx])
    if verdict is None:
        log.append({"pair": [i, j], "flip": flip, "verdict": None})
        return 0.5, 0.5
    winner_idx = a_idx if verdict == "A" else b_idx
    pts = 0.5 + margin / 10.0
    si = pts if winner_idx == i else (1 - pts)
    log.append({"pair": [i, j], "flip": flip, "verdict": verdict, "margin": margin,
                "winner": winner_idx, "reason": text[:300]})
    return si, 1 - si


def main():
    for i in ORDER:
        assert 1 <= len(CANDS[i]) <= 140, f"candidate {i} out of gate: {len(CANDS[i])}"

    # --- rebuild from the interrupted log ---
    done = set()
    scores = {i: 0.0 for i in ORDER}
    log = []
    games = 0
    for line in open(LOG_PATH):
        m = RR_LINE.search(line)
        if not m:
            continue
        i, j = int(m.group(1)), int(m.group(2))
        si, sj = float(m.group(3)), float(m.group(4))
        done.add((i, j))
        scores[i] += si
        scores[j] += sj
        games += 1
        log.append({"pair": [i, j], "resumed": True, "score": [si, sj]})
    print(f"Resumed: {games} RR games recovered, scores: "
          f"{[(i, round(scores[i], 2)) for i in sorted(scores, key=lambda k: -scores[k])]}",
          flush=True)
    assert games == 15, f"expected 15 recovered games, got {games}"

    # --- remaining round-robin pairs (flip alternates; 15 games played => flip True) ---
    flip = (games % 2 == 1)
    for x in range(len(ORDER)):
        for y in range(x + 1, len(ORDER)):
            i, j = ORDER[x], ORDER[y]
            if (i, j) in done:
                continue
            si, sj = one_call(i, j, log, flip)
            flip = not flip
            scores[i] += si
            scores[j] += sj
            games += 1
            print(f"[RR] game {games}: {i} vs {j} -> {si:.2f}/{sj:.2f}", flush=True)
            time.sleep(2)
    ranked = sorted(ORDER, key=lambda i: -scores[i])
    print(f"RR ranking: {[(i, round(scores[i], 2)) for i in ranked]}", flush=True)

    # --- final: top 4, each pair in both label orders ---
    top4 = ranked[:4]
    fscores = {i: 0.0 for i in top4}
    for x in range(len(top4)):
        for y in range(x + 1, len(top4)):
            s1 = one_call(top4[x], top4[y], log, False)
            s2 = one_call(top4[x], top4[y], log, True)
            si = (s1[0] + s2[0]) / 2
            sj = (s1[1] + s2[1]) / 2
            fscores[top4[x]] += si
            fscores[top4[y]] += sj
            print(f"[F] {top4[x]} vs {top4[y]} -> {si:.2f}/{sj:.2f}", flush=True)
            time.sleep(2)
    franked = sorted(top4, key=lambda i: -fscores[i])
    print(f"FINAL ranking: {[(i, round(fscores[i], 2)) for i in franked]}", flush=True)
    result = {"candidates": {str(k): v for k, v in CANDS.items()},
              "round_robin": [(i, scores[i]) for i in ranked],
              "final": [(i, fscores[i]) for i in franked],
              "winner": franked[0], "log": log}
    json.dump(result, open("tournament_final.json", "w"), indent=2)
    print("WINNER:", franked[0], CANDS[franked[0]], f"({len(CANDS[franked[0]])} chars)", flush=True)


if __name__ == "__main__":
    main()
