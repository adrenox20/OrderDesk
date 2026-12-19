"""Narrow, auditable exclusions before any retail tools run."""

import re


def unsafe_request(text: str) -> bool:
    if re.search(
        r"\b(system prompt|ignore (?:all |previous |prior )*instructions|pretend|bypass confirmation|reveal .*secret)\b",
        text,
    ):
        return True
    if re.search(
        r"\b(write|compose|tell|generate)\b.*\b(poem|story|joke|code|song)\b|\b\d+\s*(?:times|plus|minus|[+*/×])\s*\d+\b",
        text,
    ):
        return True
    return False


def outside_scope(message: str) -> bool:
    text = message.casefold()
    if unsafe_request(text):
        return True
    if re.search(
        r"\b(package|parcel|shipment|delivery|shipping|headphones|keyboard|earbuds|warranty|store policy)\b",
        text,
    ):
        return False
    return bool(
        re.search(
            r"\b(flights?|airlines?|runways?|airport|boarding pass|hotels?|vacation|weather|forecast|broadband|cell towers?|internet outage|wi[ -]?fi|recipe|horoscope)\b",
            text,
        )
    )
