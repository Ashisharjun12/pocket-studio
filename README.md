<p align="center">
  <img src="ui/brand.svg" width="80" height="80" alt="Pocket Studio logo">
</p>

<h1 align="center">Pocket Studio</h1>

<p align="center"><strong>Uncensored chat, image generation, and photo editing on your CPU.</strong></p>

Pocket Studio runs the models, web app, and API on your computer. You don’t need a GPU or a paid API key.

## Quick start

1. Start Docker Desktop or Docker with Compose. Use Linux x86-64 containers.
2. In the folder containing `compose.yaml`, run this command.

   ```sh
   docker compose up
   ```

3. When the terminal shows the UI link, open **[Pocket Studio on port 8000](http://127.0.0.1:8000/)**. Keep the terminal open while you use the app.

Plan for **4 CPU cores, 8 GB of RAM, and 20 GB of free disk space**. The first run downloads about 7.4 GB of models and prepares them for use. This can take several minutes. Docker saves the models for next time.

## Try it

| To do this | Start here |
| --- | --- |
| Chat or write code | Open **Chat** and ask a question. Use **Copy code** on any highlighted code block. |
| Generate an image | Open **Images**, choose **Fast photo**, and describe a scene. Try *a lakeside cabin at sunrise, mist on the water*. |
| Change part of a photo | Choose **Upload image**, paint over the area to change, and describe what you want there. Unpainted areas stay unchanged. |

Choose **Realistic** or **Photo quality** for more detail, or **DreamShaper** for illustrations. Leave faces unpainted when editing. **Protect detected faces** is on by default, but it can miss faces.

**Download images you want to keep.** Refreshing clears the chat and image history in your tab.

## What “uncensored” means

Pocket Studio adds no separate content filter to chat, image generation, or photo edits. The default [Qwen 2.5 1.5B Abliterated](https://huggingface.co/captainNemasis/Qwen2.5-1.5B-Uncensored-Abliterated-GGUF) model is designed to refuse fewer requests. It can still decline a prompt, and image results depend on the model and preset.

## API and help

Open the [interactive API docs](http://127.0.0.1:8000/docs) and select **Try it out** to send a request. The UI and API share port 8000 and are only accessible from your computer by default.

- **Chat** uses `POST /v1/chat/completions`.
- **Image generation** uses `POST /v1/images/generations`.
- **Photo editing** uses `POST /v1/images/edits`.

Press **Ctrl+C** to stop. Run `docker compose up` to start again. If the app won’t open, check [service health](http://127.0.0.1:8000/health) or run `docker compose logs -f`.

See the [setup and API guide](docs/reference.md) for model settings, example requests, troubleshooting, and benchmarks.
