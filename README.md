# Manim video generator

Type a topic and get a short narrated math animation. This is an early version of the video engine in [Kuro](https://github.com/mzyazuan12/Kuro).

A model writes a [Manim](https://www.manim.community) scene through OpenRouter, Manim renders it, text to speech adds the voice, and FFmpeg joins the two. Longer renders run as Celery jobs with Redis as the queue.

## Run it

```sh
cp .env.example .env   # add your OpenRouter key
docker compose up
```

Or without the queue, on port 5001:

```sh
pip install -r requirements_video.txt
python app.py
```

## Main endpoints

| Endpoint | What it does |
|---|---|
| `POST /api/generate` | make a video and wait for it |
| `POST /api/generate-async` | start a job |
| `GET /api/task-status/<id>` | check a job |
| `POST /api/upload-document` | use a document as the source |

Older notes are in `docs/notes/`.
