# Multi_Gen Studio - AI Multi Generator

## 1. Project overview

Nova Studio is a web application that generates four kinds of content from one
prompt:

- Text
- Images
- Audio narration
- Short narrated videos

The frontend is built with HTML, Tailwind CSS, and JavaScript. The backend is a
FastAPI application written in Python.

The project uses:

- **Ollama with Mistral** for text generation and video planning
- **Pollinations image generation** for images and video scenes
- **Edge TTS** for spoken audio
- **MoviePy and FFmpeg** for combining scene images and narration into videos
- **Hugging Face Inference Providers** for optional real-motion AI video clips

## 2. Main project flow

```text
User selects a mode and enters a prompt
                 |
                 v
Frontend sends POST /generate
                 |
                 v
FastAPI validates prompt and output type
                 |
       +---------+---------+---------+
       |                   |         |
      Text               Image     Audio/Video
       |                   |         |
    Ollama            Pollinations   Ollama
       |                   |         |
   Text result          PNG file   Generated script
                                     |
                              +------+------+
                              |             |
                            Audio         Video
                              |             |
                          Edge TTS     Scene images +
                           MP3 file    MP3 narration
                                            |
                                         MoviePy
                                            |
                                         MP4 file
                 |
                 v
Backend returns JSON with the generated text/file URL
                 |
                 v
Frontend displays the result and download button
```

## 3. Project structure

```text
Multi_Gen/
|-- index.html          Frontend page and styles
|-- app.js              Frontend state, API requests, and result rendering
|-- main.py             FastAPI server and generation endpoint
|-- schemas.py          Request validation model
|-- llm.py              Ollama/Mistral text and video-plan generation
|-- image.py            Pollinations image generation
|-- tts.py              Edge TTS audio generation
|-- video.py            MoviePy video rendering
|-- requirements.txt    Python dependencies
|-- run.ps1             PowerShell server launcher
|-- run.bat             Windows batch server launcher
|-- .env                Local project configuration
|-- outputs/            Generated TXT, PNG, MP3, and MP4 files
`-- venv/               Python virtual environment
```

## 4. Frontend working

### `index.html`

This file creates the complete user interface:

- Image, Video, Text, and Audio mode buttons
- Prompt text area
- Generate button
- Loading status
- Error message area
- Result preview
- Download link for generated media

Tailwind CSS is loaded from its CDN. Additional CSS controls active mode
buttons and the display of generated media.

The visibility selectors are:

```css
#status.show
#error.show
#result.show
```

JavaScript adds and removes the `show` class. These selectors are important
because each region uses an ID, not a class name.

### `app.js`

This file controls frontend behavior.

#### Mode state

```javascript
const state = { type: "image", loading: false };
```

`state.type` contains the currently selected generator. Only one mode can be
active at a time.

Each mode has its own:

- Placeholder
- Prompt hint
- Generate button text
- Loading message
- Result title

The `selectMode()` function:

1. Changes the active mode.
2. Removes the active style from the other buttons.
3. Updates `aria-selected`.
4. Updates the prompt placeholder and button label.
5. Hides the previous result and error.

The mode is protected by:

```javascript
Object.hasOwn(config, type)
```

This prevents an invalid button value from changing the application state.

#### Sending a generation request

The `generate()` function sends:

```json
{
  "prompt": "The user's prompt",
  "output_type": "image"
}
```

to:

```text
POST /generate
```

While the request runs, the generate button is disabled and the loading status
is displayed.

#### Displaying results

The `renderResult()` function uses the backend's `output_type` to choose the
correct result element:

- Text is displayed in a formatted `div`.
- Images are displayed with an `img` element.
- Audio is displayed with an `audio` player.
- Video is displayed with a `video` player.

For image, audio, and video results, a download button is also displayed.

## 5. Backend working

### `main.py`

This is the main FastAPI application.

It serves:

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Returns `index.html` |
| `/app.js` | GET | Returns the frontend JavaScript |
| `/outputs/{file}` | GET | Serves generated output files |
| `/generate` | POST | Generates the selected content |

The `outputs` directory is mounted with `StaticFiles`, which allows generated
files to be opened by the browser.

Every request receives a unique UUID. This prevents generated filenames from
overwriting each other.

Example generated filenames:

```text
outputs/6ba502ef-8845-4f37-9668-9a2dda505a14.txt
outputs/6ba502ef-8845-4f37-9668-9a2dda505a14.png
```

If generation fails, incomplete files are deleted and the API returns an HTTP
500 error with a useful message.

### `schemas.py`

Pydantic validates incoming requests:

```python
class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    output_type: Literal["text", "image", "audio", "video"] = "image"
```

This ensures:

- The prompt is not empty.
- The prompt is no longer than 2,000 characters.
- Only the four supported output types are accepted.

## 6. How each generation mode works

### Text generation

1. The frontend sends `output_type: "text"`.
2. `main.py` calls `generate_content()` in `llm.py`.
3. `llm.py` checks the models installed in Ollama.
4. It prefers the configured Mistral model.
5. The prompt is sent to Ollama's `/api/generate` endpoint.
6. The generated response is saved as a TXT file.
7. The text is returned in JSON and displayed on the page.

Text generation runs locally through Ollama.

### Image generation

1. The frontend sends `output_type: "image"`.
2. `main.py` calls `generate_image()` in `image.py`.
3. The user's prompt is enhanced with quality, lighting, composition, and
   no-watermark instructions.
4. Pollinations generates a 1280 x 720 image using the Flux model.
5. Pillow validates the response and converts it to RGB.
6. The image is saved as an optimized PNG.
7. The backend returns the PNG URL.
8. The frontend displays the image and download link.

A random seed is used, so the same prompt can produce a different image each
time.

### Audio generation

1. The frontend sends `output_type: "audio"`.
2. Ollama first converts the prompt into generated narration text.
3. `text_to_audio()` sends the narration to Edge TTS.
4. The default voice is `en-US-AriaNeural`.
5. The narration is saved as an MP3.
6. The backend returns the generated text and MP3 URL.
7. The frontend displays an audio player and download link.

### Video generation

Video generation uses the complete generation pipeline.

1. The frontend sends `output_type: "video"`.
2. Mistral acts as a video director and creates:
   - A short title
   - A 70-110 word narration
   - Three or four visual scene prompts
3. If Mistral returns malformed JSON, the project creates a fallback video
   plan automatically.
4. Edge TTS converts the narration into an MP3.
5. When `HF_TOKEN` is configured, a hosted text-to-video model generates a
   genuinely moving clip for each scene.
6. MoviePy joins the motion clips and synchronizes them with the narration.
7. Without `HF_TOKEN`, the project falls back to Pollinations scene images with
   zoom/pan animation and clearly labels the result as animated stills.
9. The video is exported as:
   - H.264 video
   - AAC audio
   - 1280 x 720 resolution
   - 30 FPS
   - MP4 format
10. The frontend displays a video player and download link.

## 7. API response examples

### Text response

```json
{
  "success": true,
  "message": "Content Generated Successfully",
  "text": "Generated content...",
  "text_file": "/outputs/unique-id.txt",
  "output_type": "text"
}
```

### Image response

```json
{
  "success": true,
  "text": "Original image prompt",
  "text_file": "/outputs/unique-id.txt",
  "image_file": "/outputs/unique-id.png",
  "output_type": "image"
}
```

### Audio response

```json
{
  "success": true,
  "text": "Generated narration...",
  "text_file": "/outputs/unique-id.txt",
  "audio_file": "/outputs/unique-id.mp3",
  "output_type": "audio"
}
```

### Video response

```json
{
  "success": true,
  "text": "Generated narration...",
  "text_file": "/outputs/unique-id.txt",
  "audio_file": "/outputs/unique-id.mp3",
  "video_file": "/outputs/unique-id.mp4",
  "output_type": "video",
  "title": "Generated video title",
  "scene_count": 4
}
```

## 8. Installation

### Requirements

Install these applications:

- Python
- Ollama
- FFmpeg

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

Install the Mistral model:

```powershell
ollama pull mistral
```

Make sure Ollama is running before starting Nova Studio.

## 9. Configuration

The current `.env` file contains:

```env
MODEL_NAME=mistral:latest
```

Optional settings:

```env
MODEL_NAME=mistral:latest
OLLAMA_BASE_URL=http://127.0.0.1:11434
POLLINATIONS_API_KEY=your_optional_api_key
HF_TOKEN=hf_your_token_with_inference_providers_permission
VIDEO_PROVIDER=fal-ai
VIDEO_MODEL=meituan-longcat/LongCat-Video
```

Do not commit real API keys to source control.

## 10. Running the project

Using PowerShell:

```powershell
.\run.ps1
```

Using Command Prompt:

```bat
run.bat
```

The server runs at:

```text
http://127.0.0.1:8000
```

Open this address in a browser. Do not open `index.html` directly from the file
system because the frontend expects the FastAPI routes.

## 11. Dependencies

| Package | Purpose |
|---|---|
| `fastapi` | Backend web framework |
| `uvicorn` | FastAPI development server |
| `requests` | Ollama and image-service HTTP requests |
| `python-dotenv` | Loads `.env` configuration |
| `pydantic` | Request validation |
| `moviepy` | Video creation and editing |
| `Pillow` | Image validation and PNG conversion |
| `edge-tts` | Text-to-speech narration |
| `huggingface_hub` | Hosted real-motion text-to-video generation |

MoviePy also requires FFmpeg for MP4 rendering.

## 12. Features and fixes added

The project currently includes:

- Four independent generation modes
- Mutually exclusive mode selection
- Correct Text and Audio button attributes
- Protection against invalid mode values
- Mode-specific prompts, hints, labels, and loading messages
- FastAPI request validation
- Unique output filenames
- Local Mistral model selection and connection errors
- Fallback video planning when model JSON is invalid
- Real image generation
- Neural voice narration
- Multi-scene cinematic video generation
- Optional real-motion AI video generation through Hugging Face providers
- Automatic animated-still fallback when no video provider token is configured
- Automatic cleanup after failed generation
- Loading and error feedback
- Image, audio, and video previews
- Download links for generated media
- Correct frontend result visibility selectors
- Validation when the backend does not return an expected media file

## 13. Common problems

### The page opens but generation cannot connect

Start the project through `run.ps1` or `run.bat`, then use:

```text
http://127.0.0.1:8000
```

### Text generation says Ollama is unavailable

Start Ollama and confirm that Mistral is installed:

```powershell
ollama list
ollama pull mistral
```

### Images or audio cannot be generated

Pollinations and Edge TTS need an internet connection.

### Video generation fails

Check all of the following:

- Ollama is running.
- Mistral is installed.
- Internet access is available.
- FFmpeg is installed and accessible.
- There is enough disk space in `outputs`.

### Output was generated but does not appear

Refresh the browser so it loads the latest `index.html` and `app.js`. Generated
files can also be checked inside the `outputs` directory.

## 14. Important notes

- Video generation takes longer because it generates narration, multiple
  images, audio, and then renders the final MP4.
- Generated files remain in `outputs` until they are manually removed.
- The application currently has no authentication or user accounts.
- The development server uses `--reload`; use a production server
  configuration before public deployment.
