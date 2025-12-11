# server.py
# FastAPI server for horizontal motor control (REST + WebSocket)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from motor import set_motor, stop_all

app = FastAPI()

# Serve UI folder
app.mount("/static", StaticFiles(directory="static"), name="static")


# --- ROOT (UI) ---
@app.get("/")
async def root():
    return FileResponse("static/index.html")


# --- REST CONTROL ---
@app.get("/control")
async def control(dir: str = "stop"):
    try:
        if dir == "left":
            set_motor(left=-0.3)
        elif dir == "right":
            set_motor(left=0.3)
        elif dir == "stop":
            stop_all()
        else:
            return {"status": "unknown command"}
        return {"status": f"ok {dir}"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}


@app.get("/stop")
async def stop():
    stop_all()
    return {"status": "stopped"}


# --- WebSocket Motor Control ---
clients = set()

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        while True:
            data = await ws.receive_json()
            left = data.get("left", 0.0)
            right = data.get("right", 0.0)

            set_motor(left=left, right=right)
            await ws.send_json({"ok": True})
    except WebSocketDisconnect:
        clients.remove(ws)
        stop_all()


# --- Start Server ---
if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=9000, reload=True)
