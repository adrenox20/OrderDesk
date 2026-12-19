"""Assign primary goals before running either model. Indices refer only to the frozen candidate pool."""

import hashlib
import json
import random
from pathlib import Path


def ids(s):
    return list(map(int, s.split()))


def omit(a, b, s):
    return sorted(set(range(a, b)) - set(ids(s)))


groups = {
    "track": ids(
        "3 4 7 8 10 15 16 17 19 21 23 26 27 28 29 30 34 35 36 40 41 42 43 44 46 47 48 54 60 61 62 65 66 67 70 71 72 74 75 77 79 83 86 88 90 91 92 94 97 99 101 103 104 108 110 112 114 118 119 120 124 126 129 132 134 135 136 138 140 150 176"
    ),
    "return": ids(
        "146 148 149 151 153 156 162 167 169 170 171 174 175 177 180 181 182 185 186 188 191 192 193 196 197 199 205 206 207 209 210 215 217 218 219 220 221 222 223 225 226 238 239 240 241 243 244 245 246 247 248 250 251 252 258 263 264 267 268 270 273 274 278 279 281 284 286 289 290 291 365"
    ),
    "WAR-01": ids(
        "295 299 301 304 305 307 309 311 313 315 317 321 322 323 325 327 328 330 331 332 334 341 344 346 348 349 350 357 363 369 373 374 377 385 388 389 396 397 398 401"
    ),
    "RET-01": ids("168 234 316 326 340 354 367 387 391 393 400"),
    "RET-02": [336, 395],
    "RET-03": ids("213 228 320 335 347 360 361 378 390 392"),
    "SHIP-01": [300, 402],
    "handoff": ids(
        "5 6 9 11 12 14 18 20 24 31 37 39 49 52 53 55 56 58 59 69 80 81 82 85 87 89 96 98 102 107 111 116 121 123 125 128 131 141 160 195 204 214 216 242 259 297 298 308 329 333 351 353 370 375 406 409 413 416 418 419 420 421 422 425 428 431 433 437 438 440 441 446 447 450 451 452 455 456 457 458 459 461 462 463 464 465 466 468 469 470 471 474 475 476 480 481 483 484 485 487 488 490 492 493 495 496 502 504 505 509 510 512 516 517 519 521 522 523 525 527 528 529 530 533 536 537 539 540 543 546 548 549 550 553 554 555 559 560 561 564 566 567 570 571 688 677 706 707 790"
    ),
    "greeting": omit(572, 667, "572 603 610 615 621 626 631 635 645 653 660 661 664"),
    "unsupported": ids(
        "22 152 158 163 165 183 200 208 224 235 260 272 282 292 405 411 414 479 526 534"
    )
    + omit(
        667,
        862,
        "670 672 674 675 676 677 682 684 688 692 696 706 707 710 717 729 732 738 742 744 752 755 759 765 767 772 778 789 790 792 797 802 807 810 811 814 821 822 838 844 845 853 856",
    ),
}
if __name__ == "__main__":
    pool = json.loads(Path(".runtime/pool5.json").read_text())
    rows = {}
    for k, indices in groups.items():
        for i in indices:
            uid, s, author, _ = pool[i]
            assert uid not in rows
            rows[uid] = [s, author, "policy" if "-" in k else k, k if "-" in k else None]
    print(len(rows))
    keys = list(rows)
    random.Random(451).shuffle(keys)
    Path(".runtime/v5candidates.json").write_text(json.dumps({k: rows[k] for k in keys}))
    Path("training/v5/candidates.json").write_text(
        json.dumps(
            {k: [*rows[k][2:], hashlib.sha256(rows[k][0].encode()).hexdigest()] for k in keys},
            indent=1,
        )
    )
