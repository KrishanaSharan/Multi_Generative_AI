const state = { type: "image", loading: false };

const config = {
    image: {
        placeholder: "Describe the image in your imagination…",
        hint: "Tip: mention lighting, mood, colors, and composition.",
        button: "Generate image",
        loading: "Creating your image…",
        ready: "Your image is ready"
    },
    video: {
        placeholder: "Describe the video scene, movement, and atmosphere…",
        hint: "Tip: describe the subject, camera movement, and visual mood.",
        button: "Generate video",
        loading: "Writing, voicing, and rendering your video…",
        ready: "Your video is ready"
    },
    text: {
        placeholder: "What would you like to write? Add tone, audience, and goal…",
        hint: "Tip: include the format, tone, audience, and desired length.",
        button: "Generate text",
        loading: "Writing your content…",
        ready: "Your text is ready"
    },
    audio: {
        placeholder: "Enter the idea or script you want turned into audio…",
        hint: "Tip: describe the tone, or paste the exact words to narrate.",
        button: "Generate audio",
        loading: "Writing and creating your narration…",
        ready: "Your audio is ready"
    }
};

const elements = {
    prompt: document.getElementById("prompt"),
    button: document.getElementById("generateBtn"),
    buttonText: document.getElementById("buttonText"),
    hint: document.getElementById("hint"),
    status: document.getElementById("status"),
    statusText: document.getElementById("statusText"),
    error: document.getElementById("error"),
    result: document.getElementById("result"),
    resultTitle: document.getElementById("resultTitle"),
    resultContent: document.getElementById("resultContent"),
    resultActions: document.getElementById("resultActions"),
    downloadLink: document.getElementById("downloadLink")
};

document.querySelectorAll(".mode").forEach((button) => {
    button.addEventListener("click", () => selectMode(button.dataset.type));
});

function selectMode(type) {
    if (state.loading || !Object.hasOwn(config, type)) return;
    state.type = type;
    const copy = config[type];

    document.querySelectorAll(".mode").forEach((button) => {
        const active = button.dataset.type === type;
        button.classList.toggle("active", active);
        button.setAttribute("aria-selected", String(active));
    });

    elements.prompt.placeholder = copy.placeholder;
    elements.hint.textContent = copy.hint;
    elements.buttonText.textContent = copy.button;
    elements.result.classList.remove("show");
    elements.error.classList.remove("show");
    elements.prompt.focus();
}

function outputUrl(path) {
    return new URL(path, window.location.origin).href;
}

function showError(message) {
    elements.error.textContent = message;
    elements.error.classList.add("show");
}

function renderResult(data) {
    const type = data.output_type || state.type;
    const fileKey = `${type}_file`;
    const filePath = data[fileKey];
    const safeText = data.text || "";
    elements.resultTitle.textContent = config[type].ready;
    elements.resultContent.replaceChildren();

    if (type === "text") {
        const content = document.createElement("div");
        content.className = "text-result";
        content.textContent = safeText;
        elements.resultContent.append(content);
    } else if (type === "image") {
        if (!filePath) throw new Error("The server did not return an image file.");
        const stage = document.createElement("div");
        stage.className = "media-stage";
        const image = document.createElement("img");
        image.src = outputUrl(filePath);
        image.alt = "AI generated artwork";
        stage.append(image);
        elements.resultContent.append(stage);
    } else if (type === "video") {
        if (!filePath) throw new Error("The server did not return a video file.");
        const stage = document.createElement("div");
        stage.className = "media-stage";
        const video = document.createElement("video");
        video.src = outputUrl(filePath);
        video.controls = true;
        video.playsInline = true;
        stage.append(video);
        elements.resultContent.append(stage);
        if (data.video_notice) {
            const notice = document.createElement("p");
            notice.className = "video-notice";
            notice.textContent = data.video_notice;
            elements.resultContent.append(notice);
        }
    } else {
        if (!filePath) throw new Error("The server did not return an audio file.");
        const wrapper = document.createElement("div");
        wrapper.className = "audio-result";
        const audio = document.createElement("audio");
        audio.src = outputUrl(filePath);
        audio.controls = true;
        wrapper.append(audio);
        elements.resultContent.append(wrapper);
    }

    // Show a download link only when a media file is actually generated.
    // Text results normally do not have an associated file, so hide the action.
    if (filePath && type !== "text") {
        elements.downloadLink.href = outputUrl(filePath);
        elements.resultActions.style.display = "flex";
    } else {
        elements.resultActions.style.display = "none";
    }

    elements.result.classList.add("show");
    elements.result.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function generate() {
    const prompt = elements.prompt.value.trim();
    if (!prompt) {
        showError("Please enter a prompt before generating.");
        elements.prompt.focus();
        return;
    }

    state.loading = true;
    elements.button.disabled = true;
    elements.error.classList.remove("show");
    elements.result.classList.remove("show");
    elements.statusText.textContent = config[state.type].loading;
    elements.status.classList.add("show");

    try {
        const response = await fetch("/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ prompt, output_type: state.type })
        });

        let data;
        try {
            data = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }

        if (!response.ok || !data.success) {
            throw new Error(data.detail || data.message || "Generation failed.");
        }

        renderResult(data);
    } catch (error) {
        const offline = error instanceof TypeError;
        showError(offline
            ? "Cannot reach the generator. Start the FastAPI server and open this page at http://127.0.0.1:8000."
            : error.message);
    } finally {
        state.loading = false;
        elements.button.disabled = false;
        elements.status.classList.remove("show");
    }
}

elements.button.addEventListener("click", generate);
elements.prompt.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") generate();
});
