import uvicorn
from fastapi import FastAPI
from starlette.responses import StreamingResponse

app = FastAPI()


@app.get("/chat/conversations")
async def root():
    return {"message": "Hello World"}


async def fake_video_streamer():
    for i in range(10):
        yield b"some fake video bytes"


@app.get("/chat/messages")
async def main():
    return StreamingResponse(fake_video_streamer())


if __name__ == '__main__':
    uvicorn.run(app, port=8084)

