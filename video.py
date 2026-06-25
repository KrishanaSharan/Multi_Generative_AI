from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
    vfx,
)

VIDEO_SIZE = (1280, 720)
FPS = 30


def _moving_scene(image_path: str, duration: float, index: int):
    """Animate a still scene with a subtle cinematic push/pan."""
    base = ImageClip(image_path).with_duration(duration)

    # Fill a 16:9 HD canvas before adding the animated push-in.
    scale_to_fill = max(
        VIDEO_SIZE[0] / base.w,
        VIDEO_SIZE[1] / base.h,
    )
    zoom_start = scale_to_fill * 1.02
    zoom_amount = 0.08
    moving = base.resized(
        lambda t: zoom_start * (1 + zoom_amount * (t / max(duration, 0.1)))
    )

    # Alternate the direction so consecutive scenes feel intentionally filmed.
    directions = [
        ("center", "center"),
        ("left", "center"),
        ("right", "center"),
        ("center", "top"),
    ]
    position = directions[index % len(directions)]
    canvas = CompositeVideoClip(
        [moving.with_position(position)],
        size=VIDEO_SIZE,
        bg_color=(8, 8, 12),
    ).with_duration(duration)

    # Soft fades hide hard cuts while preserving the full scene duration.
    fade = min(0.55, duration / 5)
    return canvas.with_effects([
        vfx.FadeIn(fade),
        vfx.FadeOut(fade),
    ])


def create_video(image_paths, audio_path: str, output_path: str) -> str:
    if isinstance(image_paths, (str, Path)):
        image_paths = [str(image_paths)]
    image_paths = [str(path) for path in image_paths]
    if not image_paths:
        raise ValueError("At least one scene image is required.")

    audio = AudioFileClip(audio_path)
    duration = max(audio.duration, 4.0)
    scene_duration = duration / len(image_paths)

    clips = [
        _moving_scene(path, scene_duration, index)
        for index, path in enumerate(image_paths)
    ]
    video = concatenate_videoclips(clips, method="compose")
    video = video.with_duration(audio.duration).with_audio(audio)

    try:
        video.write_videofile(
            output_path,
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            bitrate="6000k",
            audio_bitrate="192k",
            preset="medium",
            ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
            logger=None,
        )
    finally:
        video.close()
        audio.close()
        for clip in clips:
            clip.close()

    return output_path


def _fit_motion_clip(clip: VideoFileClip, duration: float):
    """Fill the HD canvas and repeat/trim a generated clip to its scene length."""
    clip = clip.without_audio()
    scale_to_fill = max(VIDEO_SIZE[0] / clip.w, VIDEO_SIZE[1] / clip.h)
    clip = clip.resized(scale_to_fill)
    clip = CompositeVideoClip(
        [clip.with_position(("center", "center"))],
        size=VIDEO_SIZE,
        bg_color=(8, 8, 12),
    )

    if clip.duration < duration:
        repeats = max(1, int(duration / clip.duration) + 1)
        clip = concatenate_videoclips([clip] * repeats, method="compose")

    return clip.subclipped(0, duration)


def create_video_from_clips(clip_paths, audio_path: str, output_path: str) -> str:
    """Combine genuinely generated motion clips and add narration."""
    clip_paths = [str(path) for path in clip_paths]
    if not clip_paths:
        raise ValueError("At least one generated motion clip is required.")

    audio = AudioFileClip(audio_path)
    scene_duration = audio.duration / len(clip_paths)
    source_clips = [VideoFileClip(path) for path in clip_paths]
    clips = [
        _fit_motion_clip(clip, scene_duration)
        for clip in source_clips
    ]
    video = concatenate_videoclips(clips, method="compose")
    video = video.with_duration(audio.duration).with_audio(audio)

    try:
        video.write_videofile(
            output_path,
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            bitrate="6000k",
            audio_bitrate="192k",
            preset="medium",
            ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
            logger=None,
        )
    finally:
        video.close()
        audio.close()
        for clip in clips:
            clip.close()
        for clip in source_clips:
            clip.close()

    return output_path
