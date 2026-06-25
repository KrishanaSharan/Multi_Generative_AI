import os
import json
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
# The project configuration must win over stale terminal/system variables.
load_dotenv(BASE_DIR / ".env", override=True)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
CONFIGURED_MODEL = os.getenv("MODEL_NAME", "mistral:latest").strip() or "mistral:latest"


def _resolve_model() -> str:
    """Return an installed Ollama model, preferring the configured Mistral model."""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        response.raise_for_status()
        installed = {
            model.get("name")
            for model in response.json().get("models", [])
            if model.get("name")
        }
    except requests.RequestException as exc:
        raise RuntimeError(
            "Cannot connect to Ollama. Start Ollama, then try again."
        ) from exc

    if CONFIGURED_MODEL in installed:
        return CONFIGURED_MODEL

    # Ollama may report either the full tag or a shortened model name.
    mistral_models = sorted(
        name for name in installed if name == "mistral" or name.startswith("mistral:")
    )
    if "mistral:latest" in mistral_models:
        return "mistral:latest"
    if mistral_models:
        return mistral_models[0]

    available = ", ".join(sorted(installed)) or "none"
    raise RuntimeError(
        "Mistral is not installed in Ollama. Run `ollama pull mistral`. "
        f"Installed models: {available}."
    )


def generate_content(prompt: str) -> str:
    if not prompt or not prompt.strip():
        raise ValueError("A prompt is required.")

    model_name = _resolve_model()

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": model_name,
                "prompt": prompt.strip(),
                "stream": False,
                "keep_alive": "10m",
                "options": {
                    "num_predict": 512,
                    "temperature": 0.7,
                },
            },
            # A local model may need extra time for its first cold start.
            timeout=(5, 180),
        )
        response.raise_for_status()
    except requests.ConnectTimeout as exc:
        raise RuntimeError("Ollama did not respond. Make sure Ollama is running.") from exc
    except requests.ConnectionError as exc:
        raise RuntimeError(
            "Cannot connect to Ollama. Start Ollama, then try again."
        ) from exc
    except requests.ReadTimeout as exc:
        raise RuntimeError(
            "The local AI model is still taking too long. Try a shorter prompt "
            "or restart Ollama."
        ) from exc
    except requests.HTTPError as exc:
        if exc.response is not None:
            try:
                message = exc.response.json().get("error")
            except ValueError:
                message = None
            if message:
                raise RuntimeError(f"Ollama: {message}") from exc
        raise RuntimeError("Ollama could not generate the content.") from exc

    payload = response.json()
    generated = payload.get("response", "").strip()
    if not generated:
        raise RuntimeError("Ollama returned an empty response.")

    return generated


def _fallback_video_plan(prompt: str) -> dict:
    """Build a valid storyboard even when Mistral returns malformed JSON."""
    subject = " ".join(prompt.strip().split())
    short_title = " ".join(subject.split()[:8]).strip(".,!?") or "Generated video"
    narration = (
        f"Watch this story come to life: {subject}. "
        "The scene opens by introducing the setting and its main subject. "
        "The action then develops naturally as the camera moves closer, "
        "revealing expressive details and a clear sense of motion. "
        "The story builds toward its most memorable moment before ending "
        "with a polished cinematic final shot."
    )
    common = (
        "single coherent 16:9 cinematic frame, professional film still, "
        "realistic depth, natural motion cues, detailed lighting, no collage, "
        "no split screen, no text, no captions, no watermark"
    )
    return {
        "title": short_title,
        "narration": narration,
        "scenes": [
            f"{subject}. Wide establishing shot introducing the location and main subject, {common}.",
            f"{subject}. The action begins, medium tracking shot with the subject visibly moving through the scene, {common}.",
            f"{subject}. Peak action moment, dynamic close camera angle, expressive movement and environmental interaction, {common}.",
            f"{subject}. Satisfying final moment, cinematic hero shot and resolved atmosphere, {common}.",
        ],
    }


def generate_video_plan(prompt: str) -> dict:
    """Use Mistral as a director for a concise multi-scene narrated video."""
    director_prompt = f"""
You are directing a short cinematic AI video from this request:

{prompt.strip()}

Return ONLY valid JSON with this exact structure:
{{
  "title": "short title",
  "narration": "natural voice-over of 70 to 110 words",
  "scenes": [
    {{"prompt": "detailed visual prompt for scene 1 including subject, action, setting, lighting, camera framing"}},
    {{"prompt": "detailed visual prompt for scene 2 including visible progression and a different camera framing"}},
    {{"prompt": "detailed visual prompt for scene 3 including visible progression and a different camera framing"}},
    {{"prompt": "detailed visual prompt for scene 4 including a satisfying final moment"}}
  ]
}}

Rules:
- Preserve the user's subject and requested actions.
- Every scene must describe a visibly different moment, not a collage.
- Write prompts for a single 16:9 cinematic frame with no text or watermark.
- Keep narration appropriate, coherent, and under 110 words.
"""
    try:
        model_name = _resolve_model()
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": model_name,
                "prompt": director_prompt.strip(),
                "stream": False,
                "format": "json",
                "keep_alive": "10m",
                "options": {
                    "num_predict": 900,
                    "temperature": 0.2,
                },
            },
            timeout=(5, 180),
        )
        response.raise_for_status()
        raw = response.json().get("response", "").strip()
        plan = json.loads(raw)
    except (
        requests.RequestException,
        ValueError,
        TypeError,
        json.JSONDecodeError,
    ):
        return _fallback_video_plan(prompt)

    narration = str(plan.get("narration", "")).strip()
    scenes = plan.get("scenes", [])
    scene_prompts = [
        str(scene.get("prompt", "")).strip()
        for scene in scenes
        if isinstance(scene, dict) and str(scene.get("prompt", "")).strip()
    ]
    if not narration or len(scene_prompts) < 3:
        return _fallback_video_plan(prompt)

    # Keep local rendering practical even if the model ignores the word limit.
    narration_words = narration.split()
    if len(narration_words) > 120:
        shortened = " ".join(narration_words[:120])
        last_sentence = max(
            shortened.rfind("."),
            shortened.rfind("!"),
            shortened.rfind("?"),
        )
        narration = (
            shortened[: last_sentence + 1]
            if last_sentence >= len(shortened) // 2
            else shortened.rstrip(",;:") + "."
        )

    return {
        "title": str(plan.get("title", "Generated video")).strip(),
        "narration": narration,
        "scenes": scene_prompts[:4],
    }
