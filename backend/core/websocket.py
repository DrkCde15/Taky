from fastapi import WebSocket
from typing import List, Dict

class ConnectionManager:
    def __init__(self):
        # project_id -> list of websockets
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # user_id -> list of websockets (notificacoes)
        self.user_connections: Dict[int, List[WebSocket]] = {}
        # Loop do servidor, usado para notificar a partir de endpoints sync.
        self.loop = None

    async def connect(self, websocket: WebSocket, project_id: int):
        await websocket.accept()
        self.register(websocket, project_id)

    def register(self, websocket: WebSocket, project_id: int):
        if project_id not in self.active_connections:
            self.active_connections[project_id] = []
        self.active_connections[project_id].append(websocket)

    def disconnect(self, websocket: WebSocket, project_id: int):
        if project_id in self.active_connections:
            if websocket in self.active_connections[project_id]:
                self.active_connections[project_id].remove(websocket)
            if not self.active_connections[project_id]:
                del self.active_connections[project_id]

    async def connect_user(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        self.user_connections.setdefault(user_id, []).append(websocket)

    def disconnect_user(self, websocket: WebSocket, user_id: int):
        sockets = self.user_connections.get(user_id, [])
        if websocket in sockets:
            sockets.remove(websocket)
        if not sockets:
            self.user_connections.pop(user_id, None)

    async def broadcast_to_user(self, user_id: int, message: str):
        for connection in list(self.user_connections.get(user_id, [])):
            try:
                await connection.send_text(message)
            except Exception:
                self.disconnect_user(connection, user_id)

    async def broadcast_to_project(self, project_id: int, message: str):
        if project_id in self.active_connections:
            for connection in self.active_connections[project_id]:
                try:
                    await connection.send_text(message)
                except:
                    pass

manager = ConnectionManager()
