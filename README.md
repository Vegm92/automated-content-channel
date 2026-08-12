# Muapi Studio

A minimal local site for generating images and videos through the [Muapi](https://muapi.ai) API.

- **Image** — Gemini (Nano Banana 2 Lite / 2 / Pro) and GPT (Image 1.5 / Image 2) models.
- **Video** — reference-driven generation with four slots: start frame, character, style, final frame. Pick a model family (Gemini/Veo or Seedance); the form routes to the right endpoint based on which slots you fill, and only ever offers combinations that endpoint actually supports.
- **Gallery** — every output saves flat into `generations/` with a JSON sidecar recording prompt, model, parameters, request id and cost.

## Setup

```bash
pip install -r requirements.txt
```

Put your key in `.env`:

```
MUAPI_API_KEY=your_key_here
```

## Run

```bash
python -m uvicorn app.main:app --port 8000
```

Open <http://localhost:8000>.

## How video routing works

The model is chosen by which reference slots are filled, within the family you selected:

| Slots filled | Gemini / Veo | Seedance |
|---|---|---|
| none | `veo3.1-text-to-video` | `seedance-2.5-text-to-video` |
| start | `veo3.1-image-to-video` | `seedance-2.5-image-to-video` |
| start + final | `veo3.1-image-to-video` | `seedance-2.5-first-last-frame` |
| character | `gemini-omni-text-to-video` | `seedance-2.5-omni-reference` |
| character + start | `gemini-omni-image-to-video` | `seedance-2.5-omni-reference` |
| style | `veo3.1-reference-to-video` | `seedance-2.5-omni-reference` |

A slot is offered only when the resulting endpoint supports it in that role. Filling Character on the Gemini family disables Final frame, because `gemini-omni-image-to-video` has no last-frame parameter — so the invalid combination can't be built in the first place. The aspect ratio, resolution and duration controls likewise re-render from the resolved model's own options.

Characters are registered once via `gemini-omni-character` and stored in `generations/characters.json` for reuse.

Veo 3.1 clips can be upscaled to 4k from the gallery lightbox via `veo3.1-4k-video`.

## Layout

```
app/
  main.py        FastAPI routes, background jobs
  muapi.py       submit / poll / upload / download
  registry.py    model recipes, routing, slot gating
  characters.py  character registration
  store.py       output files + JSON sidecars
  static/index.html
generations/     outputs, flat, with .json sidecars
  refs/          uploaded reference images
```
