"""Optional Kokoro worker for Core 3.14. Run on Python 3.12 over a private Unix socket.

No credentials, database, LAN listener, model URLs, or shell commands are accepted.
"""
import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .api import Speech, read_json, ApiError
from .config import Config
from .engines import Kokoro


def create_worker(config=None, synthesizer=None):
    config = config or Config()
    engine = synthesizer or Kokoro(config)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    gate = asyncio.Lock()

    @app.exception_handler(ApiError)
    async def invalid(request, error):
        return JSONResponse({"error":{"code":error.code,"message":error.message}},status_code=error.status)

    @app.post('/synthesize')
    async def synthesize(request: Request):
        speech = await read_json(request, Speech)
        voice = speech.voice or config.default_voice
        if voice not in config.voices:
            raise ApiError(422,'unknown_voice','Choose an installed voice.')
        if gate.locked():
            raise ApiError(503,'busy','Voice worker is busy.')
        await gate.acquire()
        task = asyncio.create_task(run_in_threadpool(engine.synthesize,speech.text,voice,speech.speed))
        def release(done):
            gate.release()
            if not done.cancelled():done.exception()
        task.add_done_callback(release)
        try:
            audio = await asyncio.shield(task)
        except Exception:
            raise ApiError(503,'tts_unavailable','Kokoro is unavailable; check worker dependencies and models.') from None
        return Response(audio,media_type='audio/wav',headers={'Cache-Control':'no-store'})
    return app


def main():
    import argparse
    import sys
    import uvicorn
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket',required=True,type=Path)
    args=parser.parse_args()
    if not (3,10)<=sys.version_info[:2]<(3,13):parser.error('Kokoro 0.9.4 requires Python 3.10–3.12; use Python 3.12.')
    if not args.socket.is_absolute() or not args.socket.parent.is_dir():parser.error('Use an absolute socket path inside an existing private directory.')
    if args.socket.parent.stat().st_uid!=os.getuid() or args.socket.parent.stat().st_mode&0o077:parser.error('The socket directory must belong to the worker account and have mode 0700.')
    if args.socket.exists():parser.error('Socket already exists. Verify no worker is running before removing a stale socket.')
    os.umask(0o077)
    uvicorn.run(create_worker(),uds=str(args.socket),access_log=False,log_level='warning')


if __name__=='__main__':main()
