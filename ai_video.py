import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

DEFAULT_PROVIDER = "fal-ai"
DEFAULT_MODEL = "meituan-longcat/LongCat-Video"


def real_video_enabled() -> bool:
    return bool(os.getenv("HF_TOKEN", "").strip())


def generate_motion_clip(prompt: str, output_file: str) -> str:
    """Generate a real moving video clip with a hosted Hugging Face provider."""
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "Real video generation requires HF_TOKEN in the project .env file."
        )

    try:
        from huggingface_hub import InferenceClient
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "The huggingface-hub package is missing. Run "
            "`pip install -r requirements.txt`."
        ) from exc

    provider = os.getenv("VIDEO_PROVIDER", DEFAULT_PROVIDER).strip() or DEFAULT_PROVIDER
    model = os.getenv("VIDEO_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    destination = Path(output_file)
    destination.parent.mkdir(parents=True, exist_ok=True)

    motion_prompt = (
        f"{' '.join(prompt.split())}. "
        "Continuous natural subject movement, realistic physics, coherent motion, "
        "cinematic camera movement, stable identity and environment, live-action "
        "footage, no slideshow, no still frame, no text, no captions, no watermark."
    )

    try:
        client = InferenceClient(provider=provider, api_key=token)
        video = client.text_to_video(
            motion_prompt,
            model=model,
            negative_prompt=[
                "still image",
                "slideshow",
                "frozen subject",
                "flicker",
                "warped anatomy",
                "text",
                "watermark",
            ],
        )

        if isinstance(video, (bytes, bytearray)):
            destination.write_bytes(video)
        elif hasattr(video, "read"):
            destination.write_bytes(video.read())
        elif isinstance(video, (str, Path)):
            source = Path(video)
            if not source.exists():
                raise RuntimeError("The video provider returned an invalid file.")
            destination.write_bytes(source.read_bytes())
        else:
            raise RuntimeError("The video provider returned an unsupported response.")
    except Exception as exc:
        destination.unlink(missing_ok=True)
        message = str(exc).strip() or "The hosted video model could not generate a clip."
        raise RuntimeError(f"Real video generation failed: {message}") from exc

    if not destination.exists() or destination.stat().st_size < 10_000:
        destination.unlink(missing_ok=True)
        raise RuntimeError("The hosted video model returned an invalid video file.")

    return str(destination)
