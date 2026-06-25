import asyncio
from pathlib import Path

try:
    import edge_tts
except ModuleNotFoundError as exc:
    raise RuntimeError(
        "The edge-tts package is missing from the active Python environment. "
        "Start this project with run.ps1 or run.bat."
    ) from exc

DEFAULT_VOICE = "en-US-AriaNeural"


async def _save_audio(text: str, output_file: str, voice: str) -> None:
    communicator = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate="-3%",
        volume="+0%",
    )
    await communicator.save(output_file)


def text_to_audio(
    text: str,
    output_file: str,
    voice: str = DEFAULT_VOICE,
) -> str:
    if not text or not text.strip():
        raise ValueError("Narration text is required.")

    destination = Path(output_file)
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        asyncio.run(_save_audio(text.strip(), str(destination), voice))
    except Exception as exc:
        destination.unlink(missing_ok=True)
        raise RuntimeError(
            "Could not create narration. Check the internet connection and try again."
        ) from exc

    if not destination.exists() or destination.stat().st_size < 1024:
        destination.unlink(missing_ok=True)
        raise RuntimeError("The narration service returned an invalid audio file.")

    return str(destination)
