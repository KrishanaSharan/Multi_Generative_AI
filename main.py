import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from schemas import GenerateRequest
from llm import generate_content, generate_video_plan
from tts import text_to_audio
from image import generate_image
from ai_video import generate_motion_clip, real_video_enabled
from video import create_video, create_video_from_clips

app = FastAPI(
    title="AI Multi Generator",
    version="1.0.0"
)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

app.mount(
    "/outputs",
    StaticFiles(directory=OUTPUT_DIR),
    name="outputs"
)


# Home Page
@app.get("/")
def home():
    return FileResponse(BASE_DIR / "index.html")


# Serve JavaScript
@app.get("/app.js")
def app_js():
    return FileResponse(BASE_DIR / "app.js")


# Generate API
@app.post("/generate")
def generate(data: GenerateRequest):

    uid = str(uuid.uuid4())

    text_file = OUTPUT_DIR / f"{uid}.txt"
    audio_file = OUTPUT_DIR / f"{uid}.mp3"
    image_file = OUTPUT_DIR / f"{uid}.png"
    video_file = OUTPUT_DIR / f"{uid}.mp4"
    scene_files = []
    motion_files = []

    try:
        # Images can be rendered directly from their visual prompt. Other
        # formats use the language model to expand the prompt into a script.
        video_plan = None
        if data.output_type == "image":
            generated_text = data.prompt
        elif data.output_type == "video":
            video_plan = generate_video_plan(data.prompt)
            generated_text = video_plan["narration"]
        else:
            generated_text = generate_content(data.prompt)

        with text_file.open("w", encoding="utf-8") as f:
            f.write(generated_text)

        result = {
            "success": True,
            "message": "Content Generated Successfully",
            "text": generated_text,
            "text_file": f"/outputs/{uid}.txt",
            "output_type": data.output_type,
        }

        if data.output_type in {"audio", "video"}:
            text_to_audio(generated_text, str(audio_file))
            result["audio_file"] = f"/outputs/{uid}.mp3"

        if data.output_type == "image":
            generate_image(data.prompt, str(image_file))
            result["image_file"] = f"/outputs/{uid}.png"

        if data.output_type == "video":
            if real_video_enabled():
                for index, scene_prompt in enumerate(video_plan["scenes"], start=1):
                    motion_file = OUTPUT_DIR / f"{uid}-motion-{index}.mp4"
                    generate_motion_clip(scene_prompt, str(motion_file))
                    motion_files.append(motion_file)

                create_video_from_clips(
                    [str(motion_file) for motion_file in motion_files],
                    str(audio_file),
                    str(video_file),
                )
                result["video_engine"] = "ai-motion"
            else:
                for index, scene_prompt in enumerate(video_plan["scenes"], start=1):
                    scene_file = OUTPUT_DIR / f"{uid}-scene-{index}.png"
                    generate_image(scene_prompt, str(scene_file))
                    scene_files.append(scene_file)

                create_video(
                    [str(scene_file) for scene_file in scene_files],
                    str(audio_file),
                    str(video_file),
                )
                result["video_engine"] = "animated-stills"
                result["video_notice"] = (
                    "This video uses animated still images. Add HF_TOKEN to .env "
                    "to enable real AI-generated motion."
                )
            result["video_file"] = f"/outputs/{uid}.mp4"
            result["title"] = video_plan["title"]
            result["scene_count"] = len(scene_files)

        return result

    except Exception as e:
        # Do not leave incomplete files behind after a failed generation.
        for output_file in (
            text_file,
            audio_file,
            image_file,
            video_file,
            *scene_files,
            *motion_files,
        ):
            output_file.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail=f"Could not generate {data.output_type}: {e}"
        )
