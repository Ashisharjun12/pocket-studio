<p align="center">
  <img src="ui/brand.svg" width="80" height="80" alt="Pocket Studio logo">
</p>

<h1 align="center">Pocket Studio</h1>

<p align="center"><strong>Uncensored chat, image generation, and photo editing on your CPU.</strong></p>

Pocket Studio runs the models, web app, and API on your computer. You don’t need a GPU or a paid API key.

## Quick start

1. Start Docker Desktop or Docker with Compose. Use Linux x86-64 containers.
2. Open a terminal in the project folder containing `compose.yaml` and run this command.

   ```sh
   docker compose up -d
   ```

3. When Docker finishes starting the services, open **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)** in your browser. The `-d` option runs the app in the background, so you can close the terminal.

Plan for **4 CPU cores, 8 GB of RAM, and 20 GB of free disk space**. The first run downloads about 7.4 GB of models and prepares them for use. This can take several minutes. Docker saves the models for next time.

## Which URL do I open?

Use **port 8000** on the computer running Docker. Both `127.0.0.1` and `localhost` refer to that computer. Either address works.

| Open in your browser | Using 127.0.0.1 | Using localhost |
| --- | --- | --- |
| **Pocket Studio** for chat and images | <http://127.0.0.1:8000/> | <http://localhost:8000/> |
| Interactive API docs | <http://127.0.0.1:8000/docs> | <http://localhost:8000/docs> |
| Service status | <http://127.0.0.1:8000/health> | <http://localhost:8000/health> |

**Why do the logs mention 8080?** Docker uses that port internally for the chat model. The default setup does not publish it to your browser.

If you prefer `http://localhost:8080/`, set `PORT=8080` in a file named `.env` beside `compose.yaml` and run `docker compose up -d` again. Then open <http://127.0.0.1:8080/> or <http://localhost:8080/>. The API docs move to <http://localhost:8080/docs> too.

## Try it

| To do this | Start here |
| --- | --- |
| Chat or write code | Open **Chat** and ask a question. Use **Copy code** on any highlighted code block. |
| Generate an image | Open **Images**, choose **Fast photo**, and describe a scene. Try *a lakeside cabin at sunrise, mist on the water*. |
| Change part of a photo | Choose **Upload images**, select one photo, paint over the area to change, and describe what you want there. |
| Combine two photos | Select two files at once or choose **Add image** after the first. Try **Side by side**, **Overlay**, or **Blend**. |

**To edit both photos together**, arrange them first. Choose **Whole photo** to edit the entire scene, or **Paint area** to limit changes. For a side-by-side photo, **Select center seam** marks just the join. Describe the desired result and send the prompt. **Save PNG** downloads the preview without running the model.

Choose **Realistic** or **Photo quality** for more detail, or **DreamShaper** for illustrations. Leave faces unpainted when editing. **Protect detected faces** is on by default, but it can miss faces.

**Download images you want to keep.** Refreshing clears the chat and image history in your tab.

## What “uncensored” means

Pocket Studio adds no separate content filter to chat, image generation, or photo edits. The default [Qwen 2.5 1.5B Abliterated](https://huggingface.co/captainNemasis/Qwen2.5-1.5B-Uncensored-Abliterated-GGUF) model is designed to refuse fewer requests. It can still decline a prompt, and image results depend on the model and preset.

## API and help

Open <http://127.0.0.1:8000/docs>, expand a route, and select **Try it out**. For your own app, send a `POST` request to the full URL below.

- **Chat** uses `http://127.0.0.1:8000/v1/chat/completions`.
- **Image generation** uses `http://127.0.0.1:8000/v1/images/generations`.
- **Photo editing** uses `http://127.0.0.1:8000/v1/images/edits`.
- **Combine two images** uses `http://127.0.0.1:8000/api/images/combine`.

Run `docker compose stop` to stop the app and `docker compose up -d` to start it again. Check [service health](http://127.0.0.1:8000/health) or run `docker compose logs -f` to see progress. Press **Ctrl+C** to leave the logs while the app keeps running.

See the [setup and API guide](docs/reference.md) for model settings, example requests, troubleshooting, and benchmarks.
