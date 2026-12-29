import asyncio
from pathlib import Path
from typing import Protocol
from app.core.config import settings


class StorageBackend (Protocol):
    async def save(self,key:str,data:bytes) ->None: ...
    
    async def read(self,key:str) -> None : ...
    
    async def delete(self,key:str) -> None : ...
    
    
    
class LocalStorageBackend:
    def __init__(self,base_dir:str |Path) ->None :
        self._base_dir = Path(base_dir).resolve()
        self._base_dir.mkdir(parents=True,exist_ok=True)
        
    def _resolve_path(self,key:str) -> Path:
        target = (self._base_dir/key).resolve()
        if not target.is_relative_to(self._base_dir):
            raise ValueError('invalid storage key : path traversal detected')
        return target
    
    
    async def save(self,key:str,data:bytes)-> None:
        path = self._resolve_path(key)
        
        
        def _write() -> None:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data=data)
        
        await asyncio.to_thread(_write)
        
        
    async def read(self, key: str) -> bytes:
        path = self._resolve_path(key)
        return await asyncio.to_thread(path.read_bytes)
    
    
    async def delete(self, key: str) -> None:
        path = self._resolve_path(key)

        def _unlink() -> None:
            path.unlink(missing_ok=True)

        await asyncio.to_thread(_unlink)
        
def get_storage_backend() -> StorageBackend:
    return LocalStorageBackend(base_dir=settings.STORAGE_LOCAL_DIR)