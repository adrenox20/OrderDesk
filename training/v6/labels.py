"""Adjudicate primary goals before fitting. No candidate indices are used by the router."""

import json
import random
from pathlib import Path

from training.v5.pool import load, sha


def ids(s):
    return list(map(int, s.split()))


def omit(a, b, s):
    return sorted(set(range(a, b)) - set(ids(s)))


groups = {
    "track": ids(
        "0 1 3 4 5 6 7 9 11 12 13 17 18 19 20 23 24 27 33 34 38 40 41 42 43 46 50 51 52 58 60 64 72 74 75 76 77 78 79 80 83 84 85 86 87 88 89 92 94 95 98 99 100 101 102 104 106 107 109 111 112 113 115 116 119 121 124 128 129 130 132 134 135 137 138 139 141 144 146 151 152 153"
    ),
    "return": ids(
        "155 158 159 161 163 164 165 168 172 173 176 177 178 181 186 191 192 193 195 196 203 206 207 210 211 213 218 222 223 224 225 231 232 235 236 238 239 242 243 245 246 252 255 257 258 260 264 265 272 273 280 282 283 284 290 294 295 296 297 300 302 304 305 306 308 309 733"
    ),
    "WAR-01": ids(
        "320 321 331 337 346 351 355 363 365 373 374 379 382 388 392 393 397 409 410 411"
    ),
    "RET-01": ids("202 335 340 389 398 403 405 408"),
    "RET-03": ids("310 368 404"),
    "handoff": ids(
        "2 8 10 15 16 21 22 25 28 30 32 35 37 45 47 49 55 56 65 67 69 71 81 82 93 103 105 118 123 125 127 131 140 143 145 147 149 150 154 169 170 179 180 185 187 188 189 190 198 205 208 209 217 221 228 249 263 267 277 289 307 315 338 345 361 369 377 378 385 396 399 400 414 418 738 120 380 678 755 798 327"
    )
    + omit(
        421,
        586,
        "422 427 429 450 459 471 480 493 497 503 506 507 508 512 521 522 524 536 539 540 543 545 547 553 556 559 560 562 565 566 572 573 577 580 582 583 584",
    ),
    "greeting": omit(
        586, 678, "586 587 588 591 598 607 611 625 627 628 639 644 646 655 664 668 676 677"
    ),
    "unsupported": ids(
        "157 204 212 214 215 240 247 261 266 270 275 278 281 286 287 303 354 429 450 459 522 536 586"
    )
    + omit(
        678,
        868,
        "678 681 733 755 797 798 692 694 699 710 713 719 726 732 738 745 748 750 756 762 764 779 781 782 783 784 787 793 796 804 805 806 814 818 822 823 824 831 836 858 865 866",
    ),
}
if __name__ == "__main__":
    pool = load(".runtime/pool6.json")
    rows = {}
    for k, indices in groups.items():
        for i in indices:
            uid, s, a, _ = pool[i]
            assert uid not in rows
            rows[uid] = [s, a, "policy" if "-" in k else k, k if "-" in k else None]
    keys = list(rows)
    random.Random(126).shuffle(keys)
    print(len(rows))
    Path(".runtime/v6candidates.json").write_text(json.dumps({k: rows[k] for k in keys}))
    Path("training/v6/candidates.json").write_text(
        json.dumps({k: [*rows[k][2:], sha(rows[k][0])] for k in keys}, indent=1)
    )
