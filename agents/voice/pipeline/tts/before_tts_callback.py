from collections.abc import AsyncIterable

from voice.pipeline.tts.constants import BREAK_1S_XML_TAG, SILENCE_XML_TAG

ABBREVATIONS = {
    "sq.": "square",
    "ft.": "feet",
    "sqft.": "square feet",
    "**": "",

    #add break time which is supported across providers
    SILENCE_XML_TAG: BREAK_1S_XML_TAG
}

async def replace_words(text: str | AsyncIterable[str]) -> str | AsyncIterable[str]:
    """Replace asterisks (**) with nothing"""
    if isinstance(text, str):
        for abbrev in ABBREVATIONS:
            text = text.replace(abbrev, ABBREVATIONS[abbrev])
        return text

    # handle when you need to replace words in a stream
    async def process_stream():
        buffer = ""
        async for chunk in text:
            buffer += chunk
            should_yield = True
            for abbrev in ABBREVATIONS:
                if abbrev in buffer:
                    buffer = buffer.replace(abbrev, ABBREVATIONS[abbrev])

                if abbrev.startswith(buffer.strip()):
                    #abbrevation potentially found, donot yield yet
                    should_yield = False
                    break

            if should_yield:
                to_yield = buffer
                buffer = ""
                yield to_yield

    return process_stream()
