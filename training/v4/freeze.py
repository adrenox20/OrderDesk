import hashlib
import json
import random
from pathlib import Path

from training.v4.select_test import load, norm, previous

pool = load(".runtime/v4pool.json")


def ids(s):
    return list(map(int, s.split()))


def omit(a, b, s):
    return sorted(set(range(a, b)) - set(ids(s)))


groups = {
    "track": ids(
        "0 1 2 3 4 5 7 8 9 10 11 13 14 16 17 18 21 22 24 25 26 28 29 30 32 33 35 36 37 38 39 42 43 44 45 46 47 49 50 51 52 54 56 60 62 63 67 69 70 71 73 74 75 76 77 81 82 85 86 87 88 90 91 92 94 96 98 99 100 101 104 105 107 109 110 111 112 114 116 117 118"
    ),
    "return": ids(
        "123 125 126 131 134 135 137 138 142 143 152 153 154 155 157 158 159 161 163 165 166 174 176 177 178 182 183 184 186 189 191 194 195 196 197 199 202 204 206 207 209 210 211 217 218 219 220 223 230 231 234 235 238"
    ),
    "WAR-01": ids(
        "240 241 242 244 245 246 247 249 250 251 253 254 257 258 259 261 262 263 264 267 272 274 280 291 292 294 295 296 298 303 304 305 310 312 313 314 317 318 319 324 325 326 327 328 329 331 337 339"
    ),
    "RET-01": ids("149 171 282 297 322 323"),
    "SHIP-01": [255],
    "RET-03": [133, 173, 279],
    "handoff": ids(
        "6 12 34 40 53 57 61 65 78 83 95 102 108 119 129 156 179 192 193 205 221 226 239 641 663"
    )
    + omit(
        340,
        490,
        "342 346 355 356 369 371 374 375 380 381 384 386 387 388 393 399 401 404 411 418 432 438 450 463 464 472 476 483 485",
    ),
    "greeting": omit(490, 575, "491 493 505 511 551 555 566"),
    "unsupported": ids("145 160 169 188 203 212 214 216 233")
    + omit(
        575,
        735,
        "579 583 584 597 602 605 613 622 625 631 639 641 644 652 657 663 671 672 677 683 686 693 715 719 734",
    ),
}
rng = random.Random(460)
manifest = {}
texts = {}
for k, rows in groups.items():
    rng.shuffle(rows)
    n = {"handoff": 114, "greeting": 65, "unsupported": 129}.get(k, len(rows))
    for i in rows[:n]:
        uid, s, author, _ = pool[i]
        assert uid not in manifest
        manifest[uid] = [
            "policy" if "-" in k else k,
            k if "-" in k else None,
            hashlib.sha256(s.encode()).hexdigest(),
        ]
        texts[uid] = s
print(len(manifest))
authors, seen = previous()
for uid, s, a, _ in pool:
    authors.add(a)
    seen.add(norm(s))


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


Path(".runtime/block.json").write_text(
    json.dumps([sorted(map(sha, authors)), sorted(map(sha, seen))])
)
Path(".runtime/v4test.json").write_text(json.dumps(texts))
Path("training/v4/test.json").write_text(json.dumps(manifest, indent=1))
