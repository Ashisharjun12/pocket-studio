# Pocket Studio setup and API guide

[Back to Pocket Studio](../README.md)

Run the commands in this guide from the project folder containing `compose.yaml`. Start Docker and run `docker compose up -d` to launch the app in the background.

| Open in your browser | Purpose |
| --- | --- |
| [http://127.0.0.1:8000/](http://127.0.0.1:8000/) | Chat and image editor |
| [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | Interactive FastAPI docs with **Try it out** |
| [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) | Check that `ready` is true |
| [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json) | API schema for client tools |

FastAPI serves the HTML, CSS and JavaScript bundled from `ui/`. The UI and all public API routes share the same port. Only this computer can connect by default. Port 8080 is private to Docker for the chat engine.

## First run and storage

The configuration targets 4 vCPUs, 8 GB RAM and 20 GB of storage. Docker checks that both native inference programs can start during the build.

The first run downloads Docker dependencies and about 7.36 GB of model files. Setup creates two optimized checkpoints in the weights volume, bringing total weights to about 11.62 GB. Allow additional disk space for Docker, the OS and build cache. Setup can take several minutes after downloading. Watch progress with `docker compose logs -f models` in another terminal. The setup container exits with code 0 after verification. The chat and API containers remain running. Rerun the same startup command after an interrupted download. The downloader checks SHA-256 hashes and resumes partial files where supported.

Compose starts `models` first, then waits for `chat` to be healthy before starting `api`. Seeing `models exited with code 0` means setup succeeded. Later launches verify cached weights and may take a little time before the UI opens.

## Stop, restart and change the port

| Task | Command |
| --- | --- |
| Stop a foreground run | Press Ctrl+C in the terminal |
| Start in the background | `docker compose up -d` |
| Stop the background services | `docker compose stop` |
| Check all services, including setup | `docker compose ps -a` |
| Follow startup logs | `docker compose logs -f` |
| Rebuild after changing backend, UI or setup code | `docker compose up --build` |
| Remove containers and keep the model cache | `docker compose down` |

Avoid `docker compose down -v` unless you intend to delete the model volume. To change the host port, set `PORT=8088` in a file named `.env` beside `compose.yaml`, then run `docker compose up` again. The UI moves to [http://127.0.0.1:8088/](http://127.0.0.1:8088/) and the docs to [http://127.0.0.1:8088/docs](http://127.0.0.1:8088/docs).

## Local models

| Task | Model | Runtime |
| --- | --- | --- |
| Chat | [Qwen2.5 1.5B Abliterated Q4_K_M](https://huggingface.co/captainNemasis/Qwen2.5-1.5B-Uncensored-Abliterated-GGUF) · 986 MB | [llama.cpp](https://github.com/ggml-org/llama.cpp) with a 4,096-token context |
| Images | [DreamShaper 8 LCM Q4_0](https://huggingface.co/haven-ai-companion/dreamshaper8-lcm-gguf) · 1.63 GB and [TAESD](https://huggingface.co/NishQ1/vora-create-sd15/tree/main) · 9.8 MB | [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) with LCM sampling and guidance 1 |
| Photography | [Realistic Vision V5.1 FP16 and inpainting](https://huggingface.co/SG161222/Realistic_Vision_V5.1_noVAE/tree/main) · 2.13 GB each | [LCM adapter](https://huggingface.co/latent-consistency/lcm-lora-sdv1-5) · 135 MB and [full VAE](https://huggingface.co/stabilityai/sd-vae-ft-mse-original) · 335 MB |

DreamShaper already includes LCM. For Realistic Vision, setup combines the adapter with each SD 1.5 checkpoint once and retains the originals for standard sampling. The tiny decoder trades fine detail for lower CPU cost. See the linked model cards for licenses and use restrictions.

### Choose the chat model

The default `CHAT_VARIANT=abliterated` loads a community version of Qwen modified to reduce refusals. The UI and API apply no additional chat content filter. The model can still refuse, miss instructions or give inaccurate answers.

To restore [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), set `CHAT_VARIANT=standard` in `.env` beside `compose.yaml`. Run `docker compose up -d` after changing the setting. Only one model runs at a time. Setup downloads the selected checkpoint if missing and keeps both files cached if you switch. The standard checkpoint uses an additional 1.12 GB of disk space.

Check the model name in chat settings or `chat_model.id` at [GET /health](http://127.0.0.1:8000/health). Omit `model` in chat requests to use the active checkpoint. The original ID `qwen2.5-1.5b` remains a compatibility alias for the active model. The ID `qwen2.5-1.5b-abliterated` is accepted only when that variant is active.

## Choosing a preset

In **Images**, click the model name and choose a preset. The same IDs work as the `model` field in JSON or multipart requests. Omit `size` and `steps` to use preset defaults. Query `GET /api/image-presets` for current defaults and limits. The old DreamShaper mode remains available by passing `"model":"dreamshaper-8-lcm"`.

| Preset | Model ID | Size and steps | Method |
| --- | --- | --- | --- |
| Fast photo | `realistic-vision-5.1-fast` | 256×256, 3 | Realistic Vision LCM, tiny decoder |
| Realistic | `realistic-vision-5.1-lcm` | 512×512, 6 | Realistic Vision LCM, full VAE |
| Photo quality | `realistic-vision-5.1` | 512×512, 20 | DPM++ 2M Karras, full VAE |
| DreamShaper | `dreamshaper-8-lcm` | 384×384, 4 | DreamShaper LCM, tiny decoder |

Fast photo targets short CPU renders. A sub-minute render depends on the host, available CPU time and how quickly weights can be read. Larger images and Photo quality can take several minutes. Use the asynchronous API for slow renders. Image editing automatically selects the matching Realistic Vision inpainting weights for all three photo presets. Face protection and original-size compositing stay enabled.

One FastAPI worker admits one inference at a time. Overlapping requests return HTTP 429 with a Retry-After header. Keep the single worker because the CPU reservation and temporary jobs live in memory. The chat service stays loaded with a 2 GiB limit. Each image starts its own process inside the 5 GiB API container and releases memory on exit. The timeout is 40 minutes for Photo quality and 10 minutes otherwise.

## API examples

These examples use a POSIX shell. Windows users can run the same requests using **Try it out** in the interactive docs or run the cross-platform smoke test below.

```sh
curl http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Give me three names for a cafe."}],"max_tokens":100}'

curl http://127.0.0.1:8000/v1/images/generations \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"A mountain cabin beside a lake at sunrise","seed":42}' \
  -o result.json
```

The endpoints support a subset of the OpenAI request shapes. Chat returns `choices[0].message.content`. Send the prior messages to continue a conversation. Streaming is disabled. The UI sends up to 15 recent messages and trims long histories. Images return one PNG in `data[0].b64_json` plus the seed. Use the job endpoints for clients with short request timeouts.

| Method and route | Behavior |
| --- | --- |
| GET /health | Returns readiness, busy state and whether a key is required |
| POST /api/jobs | Accepts the image request above and returns HTTP 202 with an id |
| GET /api/jobs/{id} | Poll every 1–2 seconds for running, completed or failed |
| GET /api/images/{id} | Returns the completed PNG |
| DELETE /api/jobs/{id} | Cancels a render or frees its cached image |

The API retains up to 12 jobs for up to 15 minutes after completion. Restarting the API clears all jobs. The UI fetches and deletes each job, then keeps its copy in tab memory. The UI history and key disappear on refresh. Generated files can contain prompt metadata.

## Edit an image

In **Images**, click **Upload images**, select a PNG, JPEG or WebP, and paint over the area to change. Use **Erase** to correct the selection. Describe what should appear inside it. For example, paint a wall and enter “dark blue wall with soft warm lights”. Start with four steps and 55% strength. Lower strength keeps more detail. For another pass choose **Edit image** under a result.

**Paint area** is the default in the browser. The editor masks the generation pass and composites the result into the original photo. The transition softens inside the selection. All unpainted RGB pixels remain unchanged. **Whole photo** makes the entire frame eligible for edits and starts at 40% strength. The editor preserves the oriented dimensions. Working size controls inference resolution.

**Protect detected faces** is on by default. The API runs [OpenCV YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) locally and excludes expanded rectangles around detected faces, even if painted. Detection can miss faces, especially small, obstructed or angled ones. Leave any face or other detail you want to preserve unpainted. A protected rectangle can also cover nearby areas. Disable protection only if you want control of those areas.

The photo limit is 8 MiB and 16 megapixels. The server applies EXIF orientation, decodes to RGB and removes metadata. Transparency is not retained. The temporary working images are removed after inference.

Use multipart form data for edits. The synchronous endpoint returns the same JSON as generation. The asynchronous endpoint `POST /api/edits` accepts the same fields and returns a job ID for polling through `GET /api/jobs/{id}`. Edit steps range from 2 to 8 for LCM or 10 to 25 for Photo quality. Strength ranges from 0.1 to 0.95.

Send `mask` as an opaque grayscale PNG up to 2 MiB matching the oriented photo dimensions. White selects and black preserves. The threshold is 128. Empty masks are rejected. Omitting the mask selects the whole photo for existing API clients. Both endpoints default to `protect_faces=true` and `strength=0.4`.

```sh
curl http://127.0.0.1:8000/v1/images/edits \
  -F "image=@sample.png" -F "prompt=Snowy mountains, frozen lake, pine trees in winter" \
  -F "mask=@mask.png" -F "protect_faces=true" \
  -F "strength=0.55" -F "size=384x384" -F "steps=4" -o edit.json
```

## Combine two images

Choose two photos in **Upload images**, or load one and click **Add image**. Each file can be up to 8 MiB and 16 megapixels. The first photo sets the output dimensions. **Swap** reverses the order. Set the layout before painting because changing the composition resets the selection.

| Layout | API value | How it works |
| --- | --- | --- |
| Side by side | `side_by_side` | Center-crops each photo into half the canvas. **Select center seam** marks the middle 16% for editing. |
| Overlay | `overlay` | Fits the second image into a box scaled to 50% by default. You can adjust the position, size and opacity. Transparent areas reveal the first photo. |
| Blend | `blend` | Fills the canvas with a center crop of the second photo at 50% opacity by default. |

**Save PNG** downloads the combined image directly. To edit it, describe the final scene and send the prompt. The model receives the combined preview as a single photo. Face detection applies to the composed image. A painted mask preserves unpainted pixels of that preview.

Send both files as multipart fields `image` and `image2`. Use `POST /api/images/combine` to return a PNG without inference. Add a `prompt` and use `POST /v1/images/edits` for a synchronous edit or `POST /api/edits` for a background job. The optional PNG mask must match the first photo's oriented dimensions. Without a mask the entire combined image is editable outside protected faces.

```sh
curl http://127.0.0.1:8000/api/images/combine \
  -F "image=@lake.jpg" -F "image2=@boat.png" -F "layout=overlay" \
  -F "scale=40" -F "x=50" -F "y=85" -o combined.png
```

For an overlay, `scale` ranges from 10 to 100 percent. Position values `x` and `y` range from 0 to 100 percent of the remaining space, with 50 centered. Overlay and blend accept `opacity` from 1 to 100 percent.

## Connection help

Use the dark UI served by FastAPI at [127.0.0.1:8000](http://127.0.0.1:8000/). Direct file launches and local preview servers without an API redirect there. If you changed PORT, open the configured address directly. Verify [health](http://127.0.0.1:8000/health) shows `ready` as true. A static file server alone cannot handle API calls. Generation, chat and edits require POST. Browsing to those URLs sends GET and opens the interactive docs. If using a custom client, send Content-Length and use JSON for chat and generation, multipart for edits.

## Remote access

Compose only publishes FastAPI on 127.0.0.1. The chat server has no host port. The default key is empty for local development. For a private VPS, install Docker Compose, copy this project there, set a long random `API_KEY` in `.env` and start the stack. Use an SSH tunnel, for example `ssh -L 8000:127.0.0.1:8000 user@host`, then open the local URL. Enter the same key in Settings or send `Authorization: Bearer YOUR_KEY`. The API key is shared across clients. Jobs have no per-user isolation. For wider access use an authenticated HTTPS reverse proxy with request size and rate limits. Protect the entire site including /docs. The setup is intended for a single trusted user.

## Tests

After building, run the isolated tests. These run face detection locally and mock diffusion and chat. The reference-photo test runs when `tests/images.jpg` is present.

```sh
docker compose run --rm --no-deps -v "./tests:/srv/tests:ro" api python -m unittest discover -s tests -v
```

Against a running instance, use Python 3.10+ to call both real models and validate the PNG. Set the shell environment variables `STUDIO_URL` and `API_KEY` if needed. Choose an unused output filename.

```sh
python scripts/smoke.py --output sample.png
```

Time three complete HTTP generations with different seeds. Use the second command to compare DreamShaper under the same settings.

```sh
python scripts/benchmark.py
python scripts/benchmark.py --model dreamshaper-8-lcm --size 256x256 --steps 3
```

These local Docker measurements used a Ryzen 5 5500U with four CPUs allocated to the API. Each run used the same cabin prompt with a different seed.

| Fast photo settings | End-to-end generation time |
| --- | --- |
| 256×256, 3 steps | 25.53 s, 20.40 s, 24.86 s |
| 320×320, 4 steps | 44.85 s, 41.85 s |

These are HTTP timings on the running stack after model preparation. Initial disk reads, concurrent workloads and different VPS CPUs can take longer. A separate first inpainting request took 91 s. For the larger fast preset run `python scripts/benchmark.py --size 320x320 --steps 4`.

Check `docker compose logs --tail 50 models chat api` for startup failures. If the API is busy, wait for the current request or cancel an image in the UI. For a chat context error, start a new chat or shorten the message.
